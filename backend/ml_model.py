"""
ml_model.py
-----------
Neural network mule-detection model derived from WorkingNotebook.ipynb.

The model is a small MLP trained on transaction-level features:
    Amount_Received, Amount_Sent, Time_Gap_Mins, Path_Step,
    Repeated_Tx, Circular_Detected, Status,
    + one-hot encoded Sender_* and Receiver_* columns.

On first import the module trains itself on synthetic data so it is
immediately usable without a pre-existing dataset.  When real data is
available (data/MuleData.csv) it will be used automatically instead.
"""

import os
import json
import logging
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Optional, Dict, Any, List

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Try to import TensorFlow.  Fall back to a heuristic scorer if unavailable.
# ---------------------------------------------------------------------------
try:
    os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
    import tensorflow as tf
    from tensorflow.keras import layers, models, callbacks
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split
    TF_AVAILABLE = True
except ImportError:
    TF_AVAILABLE = False
    logger.warning("TensorFlow not available. MuleML will use heuristic fallback.")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_CSV = BASE_DIR / "data" / "MuleData.csv"
MODEL_DIR = BASE_DIR / "model"
WEIGHTS_PATH = MODEL_DIR / "mule_nn_weights.h5"
SCALER_PATH = MODEL_DIR / "scaler_params.json"
COLUMNS_PATH = MODEL_DIR / "feature_columns.json"

MODEL_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Synthetic training data generator
# ---------------------------------------------------------------------------
def _generate_synthetic_data(n: int = 400) -> pd.DataFrame:
    """
    Generate a synthetic dataset that mirrors the MuleData.csv structure.
    Normal transactions: small amounts, long gaps, low step depth.
    Mule transactions: large amounts, tiny gaps, deep chain, circular.
    """
    rng = np.random.default_rng(42)

    normal_n = n // 2
    mule_n = n - normal_n

    normal = pd.DataFrame({
        "Amount_Received": rng.uniform(50, 3000, normal_n),
        "Amount_Sent":     rng.uniform(50, 3000, normal_n),
        "Time_Gap_Mins":   rng.uniform(60, 1440, normal_n),
        "Path_Step":       rng.integers(1, 3, normal_n),
        "Repeated_Tx":     rng.integers(0, 2, normal_n),
        "Circular_Detected": np.zeros(normal_n, dtype=int),
        "Status":          np.zeros(normal_n, dtype=int),
    })
    normal["Status"] = 0

    mule = pd.DataFrame({
        "Amount_Received": rng.uniform(5000, 50000, mule_n),
        "Amount_Sent":     rng.uniform(4500, 50000, mule_n),
        "Time_Gap_Mins":   rng.uniform(0, 20, mule_n),
        "Path_Step":       rng.integers(2, 8, mule_n),
        "Repeated_Tx":     rng.integers(1, 4, mule_n),
        "Circular_Detected": rng.integers(0, 2, mule_n),
        "Status":          np.ones(mule_n, dtype=int),
    })
    mule["Status"] = 1

    df = pd.concat([normal, mule], ignore_index=True)
    df = df.sample(frac=1, random_state=42).reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Main model class
# ---------------------------------------------------------------------------
class MuleNeuralNet:
    """
    Wraps the MLP from WorkingNotebook.ipynb.

    Public API
    ----------
    predict(amount_received, time_gap_mins, path_step, repeated_tx,
            circular_detected, amount_sent=None,
            sender_acc_name=None, receiver_acc_name=None)
        -> dict with keys: status, confidence, is_mule, probability
    """

    def __init__(self):
        self.model = None
        self.scaler = None
        self.feature_columns: List[str] = []
        self._trained = False
        self._load_or_train()

    # ------------------------------------------------------------------
    def _load_or_train(self):
        if not TF_AVAILABLE:
            logger.warning("TF not available — using heuristic predictor only.")
            return

        # Try loading pre-saved weights
        if WEIGHTS_PATH.exists() and SCALER_PATH.exists() and COLUMNS_PATH.exists():
            try:
                self._load_saved()
                logger.info("MuleNN: loaded saved weights from disk.")
                return
            except Exception as exc:
                logger.warning(f"MuleNN: could not load saved model ({exc}). Retraining.")

        # Train from real CSV if available, else synthetic
        if DATA_CSV.exists():
            logger.info(f"MuleNN: training on {DATA_CSV}")
            df = self._prepare_real_data(DATA_CSV)
        else:
            logger.info("MuleNN: training on synthetic data (no MuleData.csv found).")
            df = self._prepare_synthetic_data()

        self._train(df)
        self._save()

    # ------------------------------------------------------------------
    def _prepare_real_data(self, csv_path: Path) -> pd.DataFrame:
        df = pd.read_csv(csv_path)
        sender_dummies   = pd.get_dummies(df["Sender_Acc"],   prefix="Sender",   dtype=int)
        receiver_dummies = pd.get_dummies(df["Receiver_Acc"], prefix="Receiver", dtype=int)
        df = pd.concat([df, sender_dummies, receiver_dummies], axis=1)
        df.drop(columns=["Tx_ID", "Sender_Acc", "Receiver_Acc"], inplace=True, errors="ignore")
        return df

    def _prepare_synthetic_data(self) -> pd.DataFrame:
        return _generate_synthetic_data(400)

    # ------------------------------------------------------------------
    def _train(self, df: pd.DataFrame):
        target_col = "Status"
        drop_cols  = [c for c in ["Status", "Flagged"] if c in df.columns]
        X = df.drop(columns=drop_cols)
        y = df[target_col] if target_col in df.columns else df.iloc[:, -1]

        self.feature_columns = X.columns.tolist()

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )

        self.scaler = StandardScaler()
        X_train_s = self.scaler.fit_transform(X_train)
        X_test_s  = self.scaler.transform(X_test)

        # Architecture from notebook (cell 14)
        self.model = models.Sequential([
            layers.Dense(16, activation="relu", input_shape=(X_train_s.shape[1],)),
            layers.Dropout(0.3),
            layers.Dense(8, activation="relu"),
            layers.Dropout(0.2),
            layers.Dense(1, activation="sigmoid"),
        ])

        self.model.compile(
            optimizer="adam",
            loss="binary_crossentropy",
            metrics=["accuracy"],
        )

        early_stop = callbacks.EarlyStopping(
            monitor="val_loss", patience=10, restore_best_weights=True
        )

        self.model.fit(
            X_train_s, y_train,
            epochs=100,
            validation_data=(X_test_s, y_test),
            callbacks=[early_stop],
            batch_size=4,
            verbose=0,
        )

        loss, acc = self.model.evaluate(X_test_s, y_test, verbose=0)
        logger.info(f"MuleNN trained — accuracy: {acc:.2%}, loss: {loss:.4f}")
        self._trained = True

    # ------------------------------------------------------------------
    def _save(self):
        try:
            self.model.save_weights(str(WEIGHTS_PATH))
            # Save scaler params
            scaler_params = {
                "mean_": self.scaler.mean_.tolist(),
                "scale_": self.scaler.scale_.tolist(),
                "var_": self.scaler.var_.tolist(),
            }
            SCALER_PATH.write_text(json.dumps(scaler_params))
            COLUMNS_PATH.write_text(json.dumps(self.feature_columns))
            logger.info("MuleNN: weights saved.")
        except Exception as exc:
            logger.warning(f"MuleNN: could not save weights ({exc}).")

    def _load_saved(self):
        # Reconstruct columns
        self.feature_columns = json.loads(COLUMNS_PATH.read_text())

        # Rebuild scaler
        scaler_params = json.loads(SCALER_PATH.read_text())
        self.scaler = StandardScaler()
        self.scaler.mean_  = np.array(scaler_params["mean_"])
        self.scaler.scale_ = np.array(scaler_params["scale_"])
        self.scaler.var_   = np.array(scaler_params["var_"])
        self.scaler.n_features_in_ = len(self.feature_columns)

        # Rebuild architecture and load weights
        n_features = len(self.feature_columns)
        self.model = models.Sequential([
            layers.Dense(16, activation="relu", input_shape=(n_features,)),
            layers.Dropout(0.3),
            layers.Dense(8, activation="relu"),
            layers.Dropout(0.2),
            layers.Dense(1, activation="sigmoid"),
        ])
        self.model.load_weights(str(WEIGHTS_PATH))
        self._trained = True

    # ------------------------------------------------------------------
    def predict(
        self,
        amount_received: float,
        time_gap_mins: float,
        path_step: int,
        repeated_tx: int,
        circular_detected: int,
        amount_sent: Optional[float] = None,
        sender_acc_name: Optional[str] = None,
        receiver_acc_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Returns a prediction dict.
        Falls back to rule-based heuristic if TF is unavailable or model
        not yet trained.
        """
        if not TF_AVAILABLE or not self._trained:
            return self._heuristic_predict(
                amount_received, time_gap_mins, path_step, repeated_tx, circular_detected
            )

        # Build feature vector matching training columns (from notebook cell 19)
        row = pd.Series(0.0, index=self.feature_columns)
        row["Amount_Received"] = amount_received
        row["Time_Gap_Mins"]   = time_gap_mins
        row["Path_Step"]       = path_step
        row["Repeated_Tx"]     = repeated_tx
        row["Circular_Detected"] = circular_detected
        row["Amount_Sent"]     = amount_sent if amount_sent is not None else amount_received

        if sender_acc_name:
            col = f"Sender_{sender_acc_name}"
            if col in row.index:
                row[col] = 1.0

        if receiver_acc_name:
            col = f"Receiver_{receiver_acc_name}"
            if col in row.index:
                row[col] = 1.0

        scaled = self.scaler.transform(pd.DataFrame([row]))
        prob   = float(self.model.predict(scaled, verbose=0)[0][0])
        is_mule = prob >= 0.5
        confidence = prob if is_mule else (1.0 - prob)

        return {
            "status":     "FRAUD DETECTED" if is_mule else "NORMAL",
            "is_mule":    is_mule,
            "probability": round(prob, 4),
            "confidence": round(confidence, 4),
            "source":     "neural_network",
        }

    # ------------------------------------------------------------------
    @staticmethod
    def _heuristic_predict(
        amount_received: float,
        time_gap_mins: float,
        path_step: int,
        repeated_tx: int,
        circular_detected: int,
    ) -> Dict[str, Any]:
        """Simple rule-based fallback — no ML dependency."""
        score = 0.0
        if amount_received > 10000:
            score += 0.25
        if time_gap_mins < 15:
            score += 0.30
        if path_step >= 3:
            score += 0.20
        if repeated_tx >= 2:
            score += 0.15
        if circular_detected:
            score += 0.20
        score = min(score, 1.0)
        is_mule = score >= 0.5
        return {
            "status":     "FRAUD DETECTED" if is_mule else "NORMAL",
            "is_mule":    is_mule,
            "probability": round(score, 4),
            "confidence": round(score if is_mule else 1.0 - score, 4),
            "source":     "heuristic_fallback",
        }


# Module-level singleton — imported by backend and frontend
mule_nn = MuleNeuralNet()
