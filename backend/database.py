import sqlite3
from contextlib import contextmanager
from datetime import datetime
import json
from typing import List, Dict, Any, Optional

DATABASE_PATH = "muleradar.db"


class Database:
    def __init__(self, db_path: str = DATABASE_PATH):
        self.db_path = db_path
        self.init_tables()

    def init_tables(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    account_number TEXT UNIQUE NOT NULL,
                    account_holder TEXT NOT NULL,
                    id_number TEXT,
                    phone_number TEXT,
                    balance REAL DEFAULT 0.0,
                    is_frozen BOOLEAN DEFAULT 0,
                    frozen_at TIMESTAMP,
                    is_flagged BOOLEAN DEFAULT 0,
                    risk_score REAL DEFAULT 0.0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    transaction_ref TEXT UNIQUE NOT NULL,
                    from_account TEXT NOT NULL,
                    to_account TEXT NOT NULL,
                    amount REAL NOT NULL,
                    status TEXT DEFAULT 'completed',
                    is_flagged BOOLEAN DEFAULT 0,
                    flagged_by_user TEXT,
                    flagged_at TIMESTAMP,
                    is_traced BOOLEAN DEFAULT 0,
                    trace_chain_id TEXT,
                    description TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (from_account) REFERENCES accounts(account_number),
                    FOREIGN KEY (to_account) REFERENCES accounts(account_number)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS frozen_funds (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    original_transaction_ref TEXT NOT NULL,
                    account_number TEXT NOT NULL,
                    frozen_amount REAL NOT NULL,
                    remaining_frozen REAL NOT NULL,
                    status TEXT DEFAULT 'frozen',
                    release_requested BOOLEAN DEFAULT 0,
                    requested_by TEXT,
                    admin_approved BOOLEAN DEFAULT 0,
                    approved_by TEXT,
                    approved_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    released_at TIMESTAMP,
                    FOREIGN KEY (account_number) REFERENCES accounts(account_number)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS blocklist (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    account_number TEXT NOT NULL,
                    reason TEXT,
                    flagged_by TEXT,
                    transaction_ref TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(account_number),
                    FOREIGN KEY (account_number) REFERENCES accounts(account_number)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS suspicious_activity (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    account_number TEXT NOT NULL,
                    alert_type TEXT,
                    risk_score REAL,
                    features TEXT,
                    detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    acknowledged BOOLEAN DEFAULT 0,
                    FOREIGN KEY (account_number) REFERENCES accounts(account_number)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS consent_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    account_number TEXT NOT NULL,
                    consent_type TEXT,
                    consent_given BOOLEAN,
                    ip_address TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()

    @contextmanager
    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def execute_query(self, query: str, params: tuple = ()):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor.fetchall()

    def execute_insert(self, query: str, params: tuple = ()):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor.lastrowid


db = Database()
