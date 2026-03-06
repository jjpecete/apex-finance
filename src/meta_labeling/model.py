"""Random Forest meta-labeling model for trade filtering."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import joblib
import structlog
from sklearn.ensemble import RandomForestClassifier

if TYPE_CHECKING:
    import numpy as np

logger = structlog.get_logger(__name__)

class MetaLabelModel:
    """Random Forest predicting P(profit) for trade filtering.

    Features: 1H RSI, BB position, MACD histogram, time-of-day, VRP z-score, volume delta.
    Threshold: P(profit) > 0.50 → take trade (FR-006).
    Uses class_weight='balanced' for imbalanced labels.
    """

    def __init__(self, n_estimators: int = 100, random_state: int = 42):
        self.model = RandomForestClassifier(
            n_estimators=n_estimators,
            class_weight="balanced",
            random_state=random_state,
            n_jobs=-1,
        )
        self.feature_names: list[str] = [
            "rsi_14", "bb_position", "macd_histogram",
            "hour_of_day", "vrp_zscore", "volume_delta",
        ]
        self.is_fitted = False

    def train(self, x_train: np.ndarray, y: np.ndarray) -> dict:
        """Train the model on labeled data.

        Args:
            x_train: Feature matrix (n_samples, n_features)
            y: Labels (+1 profit, -1 loss)

        Returns: Training metrics
        """
        # Convert to binary: 1 = profit, 0 = not profit
        y_binary = (y > 0).astype(int)

        self.model.fit(x_train, y_binary)
        self.is_fitted = True

        train_score = self.model.score(x_train, y_binary)
        logger.info("meta_label_trained", accuracy=train_score,
                   n_samples=len(y), n_features=x_train.shape[1])

        return {"accuracy": train_score, "n_samples": len(y)}

    def predict_probability(self, x_input: np.ndarray) -> np.ndarray:
        """Predict P(profit) for each sample."""
        if not self.is_fitted:
            raise RuntimeError("Model not fitted. Call train() first.")

        probs = self.model.predict_proba(x_input)
        # Return probability of class 1 (profit)
        return probs[:, 1]

    def should_trade(self, x_input: np.ndarray, threshold: float = 0.50) -> np.ndarray:
        """Binary decision: trade if P(profit) > threshold."""
        probs = self.predict_probability(x_input)
        return probs > threshold

    def save(self, path: str = "models/meta_label_rf.joblib") -> None:
        """Save trained model to disk."""
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": self.model, "features": self.feature_names}, path)
        logger.info("model_saved", path=path)

    def load(self, path: str = "models/meta_label_rf.joblib") -> None:
        """Load trained model from disk."""
        data = joblib.load(path)
        self.model = data["model"]
        self.feature_names = data["features"]
        self.is_fitted = True
        logger.info("model_loaded", path=path)
