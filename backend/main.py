from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from backend.database import db
from backend.models import *
from backend.tracing import TransactionTracer
from backend.fraud_detection import mule_detector
from backend.ml_model import mule_nn
from datetime import datetime
import uuid
import asyncio
from typing import Dict, Set

app = FastAPI(title="MuleRadar API", version="1.0.0")

# CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# WebSocket connections for real-time updates
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}
    
    async def connect(self, websocket: WebSocket, account_number: str):
        await websocket.accept()
        if account_number not in self.active_connections:
            self.active_connections[account_number] = set()
        self.active_connections[account_number].add(websocket)
    
    def disconnect(self, websocket: WebSocket, account_number: str):
        if account_number in self.active_connections:
            self.active_connections[account_number].discard(websocket)
    
    async def send_personal_message(self, message: str, account_number: str):
        if account_number in self.active_connections:
            for connection in self.active_connections[account_number]:
                try:
                    await connection.send_json(message)
                except:
                    pass

manager = ConnectionManager()

# Helper functions
def generate_account_number():
    return f"ACC{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:4]}"

def generate_transaction_ref():
    return f"TXN{datetime.now().strftime('%Y%m%d%H%M%S')}{uuid.uuid4().hex[:6]}"

# API Endpoints

@app.post("/api/accounts/create", response_model=AccountResponse)
async def create_account(account: AccountCreate):
    """Create a new bank account"""
    account_number = generate_account_number()
    
    db.execute_insert(
        """INSERT INTO accounts 
           (account_number, account_holder, id_number, phone_number, balance)
           VALUES (?, ?, ?, ?, ?)""",
        (account_number, account.account_holder, account.id_number, 
         account.phone_number, account.initial_balance)
    )
    
    # Log POPIA consent (implied consent for fraud protection)
    db.execute_insert(
        """INSERT INTO consent_logs 
           (account_number, consent_type, consent_given, ip_address)
           VALUES (?, ?, ?, ?)""",
        (account_number, "fraud_protection", 1, "127.0.0.1")
    )
    
    return AccountResponse(
        account_number=account_number,
        account_holder=account.account_holder,
        balance=account.initial_balance,
        is_frozen=False,
        risk_score=0.0,
        created_at=datetime.now()
    )

@app.post("/api/transactions/send", response_model=TransactionResponse)
async def send_money(transaction: TransactionCreate):
    """Send money between accounts with blocklist check"""
    
    # Check if receiver is blocklisted
    if TransactionTracer.check_blocklist(transaction.to_account):
        raise HTTPException(status_code=403, detail="This account is blocklisted for fraud")
    
    # Check sender balance
    sender = db.execute_query(
        "SELECT balance, is_frozen FROM accounts WHERE account_number = ?",
        (transaction.from_account,)
    )
    
    if not sender:
        raise HTTPException(status_code=404, detail="Sender account not found")
    
    sender = sender[0]
    
    if sender['is_frozen']:
        raise HTTPException(status_code=403, detail="Your account is frozen. Please contact support.")
    
    if sender['balance'] < transaction.amount:
        raise HTTPException(status_code=400, detail="Insufficient funds")
    
    # Check receiver exists
    receiver = db.execute_query(
        "SELECT account_number FROM accounts WHERE account_number = ?",
        (transaction.to_account,)
    )
    
    if not receiver:
        raise HTTPException(status_code=404, detail="Receiver account not found")
    
    # Process transaction
    transaction_ref = generate_transaction_ref()
    
    # Deduct from sender
    db.execute_query(
        "UPDATE accounts SET balance = balance - ? WHERE account_number = ?",
        (transaction.amount, transaction.from_account)
    )
    
    # Add to receiver
    db.execute_query(
        "UPDATE accounts SET balance = balance + ? WHERE account_number = ?",
        (transaction.amount, transaction.to_account)
    )
    
    # Record transaction
    db.execute_insert(
        """INSERT INTO transactions 
           (transaction_ref, from_account, to_account, amount, description)
           VALUES (?, ?, ?, ?, ?)""",
        (transaction_ref, transaction.from_account, transaction.to_account, 
         transaction.amount, transaction.description)
    )
    
    # Real-time risk check on receiver account
    risk = mule_detector.calculate_risk_score(transaction.to_account)
    
    # If receiver has high risk score, trigger alert
    if risk['risk_score'] > 70:
        await manager.send_personal_message({
            "type": "HIGH_RISK_ALERT",
            "account": transaction.to_account,
            "risk_score": risk['risk_score'],
            "factors": risk['factors']
        }, transaction.to_account)
    
    return TransactionResponse(
        transaction_ref=transaction_ref,
        from_account=transaction.from_account,
        to_account=transaction.to_account,
        amount=transaction.amount,
        status="completed",
        timestamp=datetime.now(),
        is_flagged=False
    )

@app.post("/api/fraud/flag")
async def flag_fraud(request: FraudFlagRequest):
    """User flags a transaction as fraud - triggers trace and freeze"""
    
    # Update transaction as flagged
    db.execute_query(
        """UPDATE transactions 
           SET is_flagged = 1, flagged_by_user = ?, flagged_at = CURRENT_TIMESTAMP
           WHERE transaction_ref = ?""",
        (request.user_account, request.transaction_ref)
    )
    
    # Trace the money forward
    trace_result = TransactionTracer.trace_forward(request.transaction_ref)
    
    if "error" in trace_result:
        raise HTTPException(status_code=404, detail=trace_result["error"])
    
    # Freeze funds in all downstream accounts
    freeze_result = TransactionTracer.freeze_funds_in_chain(trace_result)
    
    # Add the immediate receiver to blocklist
    original_txn = trace_result['original_transaction']
    TransactionTracer.add_to_blocklist(
        original_txn['to_account'],
        request.transaction_ref,
        f"Flagged as mule by {request.user_account}"
    )
    
    # Send notifications to frozen accounts
    for frozen in freeze_result['frozen_accounts']:
        await manager.send_personal_message({
            "type": "FUNDS_FROZEN",
            "amount": frozen['frozen_amount'],
            "transaction_ref": request.transaction_ref,
            "message": "Your account has been frozen due to suspected fraudulent funds. Contact your bank admin."
        }, frozen['account'])
    
    # Notify the flagging user
    await manager.send_personal_message({
        "type": "FRAUD_FLAG_SUCCESS",
        "trace_result": trace_result,
        "freeze_result": freeze_result
    }, request.user_account)
    
    return {
        "status": "success",
        "trace": trace_result,
        "freeze": freeze_result,
        "message": f"Successfully traced and froze R{freeze_result['total_frozen']:.2f} across {len(freeze_result['frozen_accounts'])} accounts"
    }

@app.post("/api/fraud/release")
async def release_funds(request: ReleaseRequest):
    """Request release of frozen funds (user) or approve release (admin)"""
    
    result = TransactionTracer.release_funds(
        request.transaction_ref,
        request.account_number,
        request.admin_approved,
        request.admin_id
    )
    
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    
    # Notify user if released
    if result['status'] == 'released':
        await manager.send_personal_message({
            "type": "FUNDS_RELEASED",
            "amount": result['released_amount'],
            "transaction_ref": request.transaction_ref
        }, request.account_number)
    
    return result

@app.get("/api/fraud/frozen/{account_number}")
async def get_frozen_funds(account_number: str):
    """Get all frozen funds for an account"""
    frozen = TransactionTracer.get_user_frozen_funds(account_number)
    return {"frozen_funds": frozen}

@app.get("/api/fraud/risk/{account_number}")
async def get_account_risk(account_number: str):
    """Get real-time risk score for an account"""
    risk = mule_detector.calculate_risk_score(account_number)
    return risk

@app.get("/api/admin/frozen/all")
async def admin_get_all_frozen():
    """Admin endpoint to view all frozen funds"""
    frozen = db.execute_query(
        """SELECT ff.*, a.account_holder, a.phone_number
           FROM frozen_funds ff
           JOIN accounts a ON a.account_number = ff.account_number
           WHERE ff.status = 'frozen'
           ORDER BY ff.created_at DESC"""
    )
    return {"frozen_funds": [dict(f) for f in frozen]}

@app.post("/api/admin/auto-flag")
async def admin_auto_flag():
    """Admin endpoint to run auto-flagging of suspicious accounts"""
    flagged = mule_detector.auto_flag_suspicious_accounts()
    return {"auto_flagged_accounts": flagged}

@app.post("/api/ml/predict")
async def ml_predict(request: MLPredictRequest):
    """Run the neural network directly on a transaction's features."""
    result = mule_nn.predict(
        amount_received   = request.amount_received,
        time_gap_mins     = request.time_gap_mins,
        path_step         = request.path_step,
        repeated_tx       = request.repeated_tx,
        circular_detected = request.circular_detected,
        amount_sent       = request.amount_sent,
        sender_acc_name   = request.sender_acc_name,
        receiver_acc_name = request.receiver_acc_name,
    )
    return result


@app.get("/api/ml/status")
async def ml_status():
    """Return the current state of the neural network model."""
    return {
        "tf_available":   hasattr(mule_nn, "_trained"),
        "model_trained":  getattr(mule_nn, "_trained", False),
        "feature_count":  len(mule_nn.feature_columns),
        "source":         "neural_network" if getattr(mule_nn, "_trained", False) else "heuristic_fallback",
    }


@app.websocket("/ws/{account_number}")
async def websocket_endpoint(websocket: WebSocket, account_number: str):
    await manager.connect(websocket, account_number)
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, account_number)

@app.get("/api/transactions/{account_number}")
async def get_transaction_history(account_number: str, limit: int = 50):
    """Get transaction history for an account"""
    transactions = db.execute_query(
        """SELECT * FROM transactions 
           WHERE from_account = ? OR to_account = ?
           ORDER BY timestamp DESC
           LIMIT ?""",
        (account_number, account_number, limit)
    )
    return {"transactions": [dict(t) for t in transactions]}

@app.get("/api/accounts/{account_number}")
async def get_account(account_number: str):
    """Get account details"""
    account = db.execute_query(
        "SELECT * FROM accounts WHERE account_number = ?",
        (account_number,)
    )
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return dict(account[0])