from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum


class TransactionStatus(str, Enum):
    COMPLETED = "completed"
    FLAGGED = "flagged"
    FROZEN = "frozen"
    RELEASED = "released"


class AccountCreate(BaseModel):
    account_holder: str
    id_number: str
    phone_number: str
    initial_balance: float = 0.0


class AccountResponse(BaseModel):
    account_number: str
    account_holder: str
    balance: float
    is_frozen: bool
    risk_score: float
    created_at: datetime


class TransactionCreate(BaseModel):
    from_account: str
    to_account: str
    amount: float
    description: Optional[str] = None


class TransactionResponse(BaseModel):
    transaction_ref: str
    from_account: str
    to_account: str
    amount: float
    status: str
    timestamp: datetime
    is_flagged: bool


class FraudFlagRequest(BaseModel):
    transaction_ref: str
    user_account: str
    reason: Optional[str] = None


class TraceResult(BaseModel):
    chain_id: str
    accounts_involved: List[str]
    transactions: List[Dict]
    total_frozen: float
    frozen_accounts: List[str]


class ReleaseRequest(BaseModel):
    transaction_ref: str
    account_number: str
    admin_approved: bool = False
    admin_id: str = "admin"


class POPIAConsent(BaseModel):
    account_number: str
    consent_risk_sharing: bool
    consent_anonymized_analysis: bool
    ip_address: str


class MLPredictRequest(BaseModel):
    amount_received: float
    time_gap_mins: float
    path_step: int
    repeated_tx: int
    circular_detected: int
    amount_sent: Optional[float] = None
    sender_acc_name: Optional[str] = None
    receiver_acc_name: Optional[str] = None
