from backend.database import db
from typing import List, Dict, Any, Set, Tuple
from datetime import datetime
import uuid
import sqlite3

class TransactionTracer:
    """Handles recursive transaction tracing and fund freezing"""
    
    @staticmethod
    def trace_forward(transaction_ref: str) -> Dict[str, Any]:
        """
        Trace money forward from a flagged transaction
        Returns all accounts and transactions in the chain
        """
        # Get the original transaction
        original_txn = db.execute_query(
            "SELECT * FROM transactions WHERE transaction_ref = ?",
            (transaction_ref,)
        )
        
        if not original_txn:
            return {"error": "Transaction not found"}
        
        original_txn = original_txn[0]
        chain_id = str(uuid.uuid4())
        
        # Recursive CTE to trace all downstream transactions
        query = """
        WITH RECURSIVE trace_chain AS (
            -- Start with the original transaction
            SELECT 
                id, transaction_ref, from_account, to_account, amount, 
                timestamp, status, 1 as depth, 
                transaction_ref as root_ref
            FROM transactions 
            WHERE transaction_ref = ?
            
            UNION ALL
            
            -- Find all transactions that received money from accounts in the chain
            SELECT 
                t.id, t.transaction_ref, t.from_account, t.to_account, 
                t.amount, t.timestamp, t.status, tc.depth + 1,
                tc.root_ref
            FROM transactions t
            INNER JOIN trace_chain tc ON t.from_account = tc.to_account
            WHERE t.timestamp > tc.timestamp
            AND depth < 20  -- Prevent infinite loops
        )
        SELECT DISTINCT * FROM trace_chain ORDER BY depth, timestamp
        """
        
        chain_transactions = db.execute_query(query, (transaction_ref,))
        
        # Get all unique accounts in the chain
        accounts_in_chain = set()
        for txn in chain_transactions:
            accounts_in_chain.add(txn['from_account'])
            accounts_in_chain.add(txn['to_account'])
        
        # Calculate current balances in each account (only the portion from this chain)
        account_balances = {}
        for account in accounts_in_chain:
            # Get all incoming amounts to this account in the chain
            incoming = sum(
                txn['amount'] for txn in chain_transactions 
                if txn['to_account'] == account
            )
            # Get all outgoing amounts from this account in the chain
            outgoing = sum(
                txn['amount'] for txn in chain_transactions 
                if txn['from_account'] == account
            )
            account_balances[account] = incoming - outgoing
        
        # Update the trace_chain_id for all transactions in this chain
        for txn in chain_transactions:
            db.execute_query(
                "UPDATE transactions SET is_traced = 1, trace_chain_id = ? WHERE id = ?",
                (chain_id, txn['id'])
            )
        
        return {
            "chain_id": chain_id,
            "original_transaction": dict(original_txn),
            "accounts_involved": list(accounts_in_chain),
            "transactions": [dict(t) for t in chain_transactions],
            "account_balances": account_balances,
            "total_chain_value": sum(account_balances.values())
        }
    
    @staticmethod
    def freeze_funds_in_chain(trace_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Freeze funds in all accounts that received money from the flagged transaction
        """
        chain_id = trace_result['chain_id']
        frozen_accounts = []
        
        for account, balance in trace_result['account_balances'].items():
            if balance > 0:  # Only freeze if they have positive balance from this chain
                # Freeze the account
                db.execute_query(
                    """UPDATE accounts 
                       SET is_frozen = 1, frozen_at = CURRENT_TIMESTAMP 
                       WHERE account_number = ?""",
                    (account,)
                )
                
                # Record frozen funds
                original_txn_ref = trace_result['original_transaction']['transaction_ref']
                db.execute_insert(
                    """INSERT INTO frozen_funds 
                       (original_transaction_ref, account_number, frozen_amount, remaining_frozen)
                       VALUES (?, ?, ?, ?)""",
                    (original_txn_ref, account, balance, balance)
                )
                
                frozen_accounts.append({
                    "account": account,
                    "frozen_amount": balance
                })
        
        return {
            "chain_id": chain_id,
            "frozen_accounts": frozen_accounts,
            "total_frozen": sum(f['frozen_amount'] for f in frozen_accounts)
        }
    
    @staticmethod
    def add_to_blocklist(account_number: str, transaction_ref: str, reason: str = "Flagged as mule account"):
        """Add account to blocklist to prevent future transfers"""
        try:
            db.execute_insert(
                """INSERT OR REPLACE INTO blocklist 
                   (account_number, reason, transaction_ref)
                   VALUES (?, ?, ?)""",
                (account_number, reason, transaction_ref)
            )
            return True
        except Exception as e:
            print(f"Error adding to blocklist: {e}")
            return False
    
    @staticmethod
    def check_blocklist(account_number: str) -> bool:
        """Check if an account is blocklisted"""
        result = db.execute_query(
            "SELECT 1 FROM blocklist WHERE account_number = ?",
            (account_number,)
        )
        return len(result) > 0
    
    @staticmethod
    def release_funds(transaction_ref: str, account_number: str, 
                     admin_approved: bool = False, admin_id: str = "admin") -> Dict[str, Any]:
        """
        Release frozen funds - either by user request or admin approval
        """
        # Get frozen fund record
        frozen_record = db.execute_query(
            """SELECT * FROM frozen_funds 
               WHERE original_transaction_ref = ? AND account_number = ? AND status = 'frozen'""",
            (transaction_ref, account_number)
        )
        
        if not frozen_record:
            return {"error": "No frozen funds found for this transaction/account"}
        
        frozen_record = frozen_record[0]
        
        if not admin_approved:
            # User requested release - mark for admin review
            db.execute_query(
                """UPDATE frozen_funds 
                   SET release_requested = 1, requested_by = ?
                   WHERE id = ?""",
                (account_number, frozen_record['id'])
            )
            return {
                "status": "pending_admin_review",
                "message": "Release requested, waiting for admin approval",
                "frozen_amount": frozen_record['frozen_amount']
            }
        
        # Admin approved release
        db.execute_query(
            """UPDATE frozen_funds 
               SET status = 'released', admin_approved = 1, 
                   approved_by = ?, approved_at = CURRENT_TIMESTAMP,
                   released_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (admin_id, frozen_record['id'])
        )
        
        # Unfreeze the account if no other frozen funds
        other_frozen = db.execute_query(
            "SELECT 1 FROM frozen_funds WHERE account_number = ? AND status = 'frozen'",
            (account_number,)
        )
        
        if len(other_frozen) == 0:
            db.execute_query(
                "UPDATE accounts SET is_frozen = 0 WHERE account_number = ?",
                (account_number,)
            )
        
        return {
            "status": "released",
            "message": f"Funds released by admin {admin_id}",
            "released_amount": frozen_record['frozen_amount']
        }
    
    @staticmethod
    def get_user_frozen_funds(account_number: str) -> List[Dict]:
        """Get all frozen funds for a user's account"""
        results = db.execute_query(
            """SELECT ff.*, t.description, t.from_account, t.to_account
               FROM frozen_funds ff
               JOIN transactions t ON t.transaction_ref = ff.original_transaction_ref
               WHERE ff.account_number = ? AND ff.status = 'frozen'""",
            (account_number,)
        )
        return [dict(r) for r in results]