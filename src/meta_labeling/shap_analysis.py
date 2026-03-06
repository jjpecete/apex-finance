"""SHAP feature importance for meta-labeling model."""
from __future__ import annotations

import numpy as np
import structlog

logger = structlog.get_logger(__name__)

class SHAPAnalyzer:
    """SHAP TreeExplainer analysis for Random Forest meta-labeling model.

    Identifies features with mean |SHAP| < 0.01 for removal.
    Per-regime analysis available.
    """

    def __init__(self, model):
        self.model = model
        self._explainer = None

    def analyze(self, x_input: np.ndarray, feature_names: list[str]) -> dict:
        """Run SHAP analysis on test data.

        Returns: {
            feature_importance: dict[str, float],
            features_to_remove: list[str],
            shap_values: np.ndarray,
        }
        """
        import shap

        if self._explainer is None:
            self._explainer = shap.TreeExplainer(self.model.model)

        shap_values = self._explainer.shap_values(x_input)

        # For binary classification, take class 1 (profit)
        shap_vals = shap_values[1] if isinstance(shap_values, list) else shap_values

        # Mean absolute SHAP per feature
        mean_abs_shap = np.mean(np.abs(shap_vals), axis=0)
        importance = dict(zip(feature_names, mean_abs_shap.tolist(), strict=False))

        # Features to remove: mean |SHAP| < 0.01
        to_remove = [f for f, v in importance.items() if v < 0.01]

        logger.info("shap_analysis_complete",
                   n_features=len(feature_names),
                   n_to_remove=len(to_remove),
                   removed=to_remove)

        return {
            "feature_importance": importance,
            "features_to_remove": to_remove,
            "shap_values": shap_vals,
        }

    def analyze_per_regime(self, x_input: np.ndarray, regimes: np.ndarray,
                           feature_names: list[str]) -> dict[str, dict]:
        """Run SHAP analysis per regime (FR-021)."""
        results = {}
        unique_regimes = np.unique(regimes)

        for regime in unique_regimes:
            mask = regimes == regime
            if mask.sum() < 10:  # Need minimum samples
                continue
            x_regime = x_input[mask]
            result = self.analyze(x_regime, feature_names)
            results[str(regime)] = result

        return results
