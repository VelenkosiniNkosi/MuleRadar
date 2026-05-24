"""
scripts/seed_data.py
--------------------
Populates the MuleRadar database with realistic test data for the demo.
Run once after starting the backend:
    python scripts/seed_data.py
"""

import sys
import os
import random
import string
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.database import db

RANDOM_SEED = 42
random.seed(RANDOM_SEED)


def rand_account() -> str:
    return "ACC" + "".join(random.choices(string.digits, k=10))


def rand_ref() -> str:
    return "TXN" + datetime.now().strftime("%Y%m%d") + "".join(random.choices(string.digits, k=6))


def ts_ago(minutes: int) -> str:
    return (datetime.now() - timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")


def seed():
    print("Seeding MuleRadar database...")

    # ── Normal accounts ──────────────────────────────────────────
    normal_accounts = [
        ("ACC0000000001", "Thabo Mokoena",   "8501015800082", "0821234001", 25000.00),
        ("ACC0000000002", "Zanele Dlamini",  "9203224800083", "0831234002", 12500.00),
        ("ACC0000000003", "Sipho Nkosi",     "7806176800084", "0841234003", 8750.00),
        ("ACC0000000004", "Lerato Sithole",  "8912054800085", "0851234004", 33000.00),
        ("ACC0000000005", "Kagiso Molefe",   "0107215800086", "0861234005", 5000.00),
    ]

    # ── Mule accounts ────────────────────────────────────────────
    mule_accounts = [
        ("ACC9999999901", "Unknown Person A", "0000000000001", "0999999901", 200.00),
        ("ACC9999999902", "Unknown Person B", "0000000000002", "0999999902", 150.00),
        ("ACC9999999903", "Unknown Person C", "0000000000003", "0999999903", 50.00),
    ]

    all_accounts = normal_accounts + mule_accounts

    for acc_num, holder, id_num, phone, balance in all_accounts:
        existing = db.execute_query(
            "SELECT id FROM accounts WHERE account_number = ?", (acc_num,)
        )
        if not existing:
            db.execute_insert(
                """INSERT INTO accounts
                   (account_number, account_holder, id_number, phone_number, balance)
                   VALUES (?, ?, ?, ?, ?)""",
                (acc_num, holder, id_num, phone, balance),
            )
    print(f"  Created {len(all_accounts)} accounts.")

    # ── Normal transactions ───────────────────────────────────────
    normal_txns = [
        (rand_ref(), "ACC0000000001", "ACC0000000002", 2500.00,  "Rent payment",        ts_ago(300)),
        (rand_ref(), "ACC0000000002", "ACC0000000003", 800.00,   "Groceries split",     ts_ago(250)),
        (rand_ref(), "ACC0000000003", "ACC0000000004", 1200.00,  "Loan repayment",      ts_ago(200)),
        (rand_ref(), "ACC0000000004", "ACC0000000005", 500.00,   "Birthday gift",       ts_ago(150)),
        (rand_ref(), "ACC0000000001", "ACC0000000005", 3000.00,  "Business payment",    ts_ago(100)),
    ]

    # ── Mule chain transactions ───────────────────────────────────
    # Victim (ACC0000000001) receives stolen funds, passes chain
    mule_ref_1 = "TXN20260523MULE01"
    mule_ref_2 = "TXN20260523MULE02"
    mule_ref_3 = "TXN20260523MULE03"

    mule_txns = [
        (mule_ref_1, "ACC0000000005", "ACC9999999901", 15000.00, "Prize winnings",  ts_ago(60)),
        (mule_ref_2, "ACC9999999901", "ACC9999999902", 14800.00, "Transfer",        ts_ago(57)),
        (mule_ref_3, "ACC9999999902", "ACC9999999903", 14600.00, "Transfer",        ts_ago(54)),
    ]

    # ── Velocity pattern on ACC9999999901 (will trigger HIGH risk) ─
    velocity_txns = []
    for i in range(22):
        velocity_txns.append((
            rand_ref(),
            f"ACC000000000{(i % 5) + 1}",
            "ACC9999999901",
            random.uniform(500, 2000),
            "Transfer",
            ts_ago(random.randint(1, 55)),
        ))

    all_txns = normal_txns + mule_txns + velocity_txns

    inserted = 0
    for ref, frm, to, amt, desc, ts in all_txns:
        existing = db.execute_query(
            "SELECT id FROM transactions WHERE transaction_ref = ?", (ref,)
        )
        if not existing:
            db.execute_insert(
                """INSERT INTO transactions
                   (transaction_ref, from_account, to_account, amount, description, timestamp)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (ref, frm, to, amt, desc, ts),
            )
            inserted += 1

    print(f"  Inserted {inserted} transactions.")

    # ── POPIA consent for all accounts ───────────────────────────
    for acc_num, _, _, _, _ in all_accounts:
        existing = db.execute_query(
            "SELECT id FROM consent_logs WHERE account_number = ?", (acc_num,)
        )
        if not existing:
            db.execute_insert(
                """INSERT INTO consent_logs
                   (account_number, consent_type, consent_given, ip_address)
                   VALUES (?, ?, ?, ?)""",
                (acc_num, "fraud_monitoring", 1, "127.0.0.1"),
            )

    print("  Consent logs created.")
    print()
    print("Seed complete. Demo accounts:")
    print("  Normal:  ACC0000000001 to ACC0000000005")
    print("  Mules:   ACC9999999901, ACC9999999902, ACC9999999903")
    print()
    print("Demo mule chain transaction refs:")
    print(f"  {mule_ref_1}  (victim -> mule A)")
    print(f"  {mule_ref_2}  (mule A -> mule B)")
    print(f"  {mule_ref_3}  (mule B -> mule C)")
    print()
    print("To demo the chain freeze:")
    print(f"  Report Fraud -> Transaction ref: {mule_ref_1}")
    print(f"  Your account: ACC0000000005")


if __name__ == "__main__":
    seed()
