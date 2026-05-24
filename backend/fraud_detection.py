"""
fraud_detection.py
------------------
Combines the notebook's neural network (via ml_model.py) with the
original heuristic Isolation Forest scorer.

Risk score is a weighted blend:
  - Heuristic rules  : up to 60 points
  - Neural network   : up to 40 points  (from ml_model.py)
Final score is capped at 100.
"""

import numpy as np
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any

from sklearn.ensemble import IsolationForest
from backend.database import db
from backend.ml_model import mule_nn

logger = logging.getLogger(__name__)


class MuleDetector:
    """Real-time mule account detection using heuristics + neural network."""

    def __init__(self):
        self.isolation_model = IsolationForest(
            contamination=0.1,
            random_state=42,
            n_estimators=100,
        )
        self._iso_trained = False

    # ------------------------------------------------------------------
    def extract_features(self, account_number: str, lookback_minutes: int = 60) -> Dict | None:
        cutoff = datetime.now() - timedelta(minutes=lookback_minutes)
        rows = db.execute_query(
            """SELECT from_account, to_account, amount, timestamp
               FROM transactions
               WHERE (from_account = ? OR to_account = ?)
               AND timestamp >= ?
               ORDER BY timestamp DESC""",
            (account_number, account_number, cutoff),
        )
        if not rows:
            return None

        incoming = [r for r in rows if r["to_account"] == account_number]
        outgoing = [r for r in rows if r["from_account"] == account_number]

        return {
            "num_incoming":        len(incoming),
            "num_outgoing":        len(outgoing),
            "total_inflow":        sum(r["amount"] for r in incoming),
            "total_outflow":       sum(r["amount"] for r in outgoing),
            "avg_inflow":          float(np.mean([r["amount"] for r in incoming])) if incoming else 0.0,
            "avg_outflow":         float(np.mean([r["amount"] for r in outgoing])) if outgoing else 0.0,
            "max_inflow":          max((r["amount"] for r in incoming), default=0.0),
            "max_outflow":         max((r["amount"] for r in outgoing), default=0.0),
            "inflow_outflow_ratio": len(incoming) / (len(outgoing) + 1),
            "unique_senders":      len(set(r["from_account"] for r in incoming)),
            "unique_receivers":    len(set(r["to_account"] for r in outgoing)),
            "velocity":            len(rows) / (lookback_minutes / 60),
            "amount_volatility":   float(np.std([r["amount"] for r in rows])) if len(rows) > 1 else 0.0,
        }

    # ------------------------------------------------------------------
    def _detect_spike(self, account_number: str) -> Dict:
        last_24h = db.execute_query(
            """SELECT amount FROM transactions
               WHERE (from_account = ? OR to_account = ?)
               AND timestamp >= datetime('now', '-1 day')""",
            (account_number, account_number),
        )
        historical = db.execute_query(
            """SELECT amount FROM transactions
               WHERE (from_account = ? OR to_account = ?)
               AND timestamp >= datetime('now', '-30 days')
               AND timestamp <  datetime('now', '-1 day')""",
            (account_number, account_number),
        )
        if len(historical) < 5:
            return {"spike_detected": False, "reason": "insufficient_data"}

        h_vals = [r["amount"] for r in historical]
        r_vals = [r["amount"] for r in last_24h]
        h_mean = float(np.mean(h_vals))
        h_std  = float(np.std(h_vals))
        r_mean = float(np.mean(r_vals)) if r_vals else 0.0
        spike  = r_mean > (h_mean + 3 * h_std)
        return {
            "spike_detected":  spike,
            "historical_mean": h_mean,
            "recent_mean":     r_mean,
            "z_score":         (r_mean - h_mean) / (h_std + 0.01),
        }

    def _detect_rapid_transfers(self, account_number: str) -> Dict:
        patterns = db.execute_query(
            """SELECT COUNT(*) as cnt
               FROM transactions t1
               JOIN transactions t2 ON t1.to_account = t2.from_account
               WHERE t1.to_account = ?
               AND t2.timestamp > t1.timestamp
               AND julianday(t2.timestamp) - julianday(t1.timestamp) < 0.0104
               AND t1.amount = t2.amount""",
            (account_number,),
        )
        count = patterns[0]["cnt"] if patterns else 0
        return {"rapid_transfers_detected": count > 0, "pattern_count": count}

    # ------------------------------------------------------------------
    def _nn_score(self, features: Dict) -> Dict:
        """
        Map account-level aggregated features to the notebook's
        transaction-level feature space and call the neural network.
        """
        inflow  = features["total_inflow"]
        outflow = features["total_outflow"]
        gap     = max(60.0 / max(features["velocity"], 0.01), 0.1)
        step    = max(int(features["unique_receivers"]), 1)
        repeated = 1 if features["num_outgoing"] > features["unique_receivers"] else 0
        rapid    = self._detect_rapid_transfers_flag(features)

        result = mule_nn.predict(
            amount_received   = inflow,
            time_gap_mins     = gap,
            path_step         = step,
            repeated_tx       = repeated,
            circular_detected = rapid,
            amount_sent       = outflow,
        )
        # Scale probability to 0-40 contribution
        nn_contribution = result["probability"] * 40.0
        return {
            "nn_contribution": nn_contribution,
            "nn_is_mule":      result["is_mule"],
            "nn_confidence":   result["confidence"],
            "nn_probability":  result["probability"],
            "nn_source":       result["source"],
        }

    def _detect_rapid_transfers_flag(self, features: Dict) -> int:
        return 1 if (features["velocity"] > 10 and
                     features["total_outflow"] >= features["total_inflow"] * 0.85) else 0

    # ------------------------------------------------------------------
    def calculate_risk_score(self, account_number: str) -> Dict:
        features = self.extract_features(account_number, lookback_minutes=60)
        if not features:
            return {"risk_score": 0.0, "risk_level": "LOW", "factors": [], "nn": None}

        risk_factors = []
        heuristic_score = 0.0

        # Heuristic 1: velocity
        if features["velocity"] > 20:
            heuristic_score += 18.0
            risk_factors.append(f"High velocity: {features['velocity']:.1f} transactions/hour")

        # Heuristic 2: many unique receivers
        if features["unique_receivers"] > 10:
            heuristic_score += 15.0
            risk_factors.append(f"Many unique receivers: {features['unique_receivers']}")

        # Heuristic 3: flow-through
        if features["total_inflow"] > 10000 and features["total_outflow"] > 9000:
            heuristic_score += 21.0
            risk_factors.append(
                f"Flow-through: R{features['total_inflow']:,.2f} in / R{features['total_outflow']:,.2f} out"
            )

        # Heuristic 4: spike
        spike = self._detect_spike(account_number)
        if spike.get("spike_detected"):
            heuristic_score += 12.0
            risk_factors.append(f"Unusual spike: z-score {spike['z_score']:.1f}")

        # Heuristic 5: rapid transfer pattern
        rapid = self._detect_rapid_transfers(account_number)
        if rapid["rapid_transfers_detected"]:
            heuristic_score += 18.0
            risk_factors.append(f"Rapid transfer pattern: {rapid['pattern_count']} occurrence(s)")

        heuristic_score = min(heuristic_score, 60.0)

        # Neural network contribution (0-40)
        nn_result = self._nn_score(features)
        nn_contrib = nn_result["nn_contribution"]
        if nn_result["nn_is_mule"]:
            risk_factors.append(
                f"Neural network: {nn_result['nn_probability']:.0%} mule probability"
            )

        total_score = min(heuristic_score + nn_contrib, 100.0)

        if total_score > 70:
            risk_level = "HIGH"
            db.execute_insert(
                """INSERT INTO suspicious_activity
                   (account_number, alert_type, risk_score, features)
                   VALUES (?, ?, ?, ?)""",
                (account_number, "HIGH_RISK_MULE", total_score, json.dumps(features)),
            )
        elif total_score > 40:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        db.execute_query(
            "UPDATE accounts SET risk_score = ? WHERE account_number = ?",
            (total_score, account_number),
        )

        return {
            "risk_score":  round(total_score, 1),
            "risk_level":  risk_level,
            "factors":     risk_factors,
            "features":    features,
            "nn":          nn_result,
        }

    # ------------------------------------------------------------------
    def auto_flag_suspicious_accounts(self) -> List[Dict]:
        accounts = db.execute_query("SELECT DISTINCT account_number FROM accounts")
        flagged = []
        for row in accounts:
            acct = row["account_number"]
            risk = self.calculate_risk_score(acct)
            if risk["risk_score"] > 70:
                db.execute_query(
                    "UPDATE accounts SET is_flagged = 1 WHERE account_number = ?",
                    (acct,),
                )
                flagged.append({"account": acct, "risk_score": risk["risk_score"], "factors": risk["factors"]})
        return flagged


mule_detector = MuleDetector()
