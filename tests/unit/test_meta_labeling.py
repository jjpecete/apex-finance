"""Tests for meta-labeling: triple-barrier labeler, RF model, and SHAP analysis (T096-T097).

Covers:
  - TripleBarrierLabeler: +1 (TP hit), -1 (SL hit), 0 (time stop)
  - TripleBarrierLabeler for SHORT direction
  - TripleBarrierLabeler label_series for multiple entries
  - MetaLabelModel: predict_probability, should_trade (P > 0.50)
  - MetaLabelModel: raises when not fitted
  - SHAPAnalyzer: features with mean |SHAP| < 0.01 flagged for removal
  - Mocks sklearn RandomForestClassifier and shap.TreeExplainer
"""

from __future__ import annotations

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from src.meta_labeling.labeler import TripleBarrierLabeler

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def labeler() -> TripleBarrierLabeler:
    """Default labeler: sl_multiplier=2.0, tp_multiplier=4.0, max_holding_bars=30."""
    return TripleBarrierLabeler(sl_multiplier=2.0, tp_multiplier=4.0, max_holding_bars=30)


@pytest.fixture()
def flat_prices() -> pd.Series:
    """100-bar price series that stays flat at 100.0."""
    return pd.Series([100.0] * 100)


# ---------------------------------------------------------------------------
# TripleBarrierLabeler tests (T096)
# ---------------------------------------------------------------------------


class TestTripleBarrierLabelerLong:
    """Test triple-barrier labeling for LONG direction."""

    def test_take_profit_hit_long(self, labeler: TripleBarrierLabeler):
        """Price rises above upper barrier -> label=+1, barrier='tp'."""
        atr = 1.0
        # Upper = 100 + 4.0 * 1.0 * 1 = 104.0
        # Create prices that surge up to 105 at bar 5
        prices = pd.Series(
            [100.0, 101.0, 102.0, 103.0, 103.5, 105.0] + [105.0] * 94
        )

        result = labeler.label(prices, entry_idx=0, atr=atr, direction=1)

        assert result["label"] == 1
        assert result["barrier"] == "tp"
        assert result["exit_price"] >= 104.0

    def test_stop_loss_hit_long(self, labeler: TripleBarrierLabeler):
        """Price drops below lower barrier -> label=-1, barrier='sl'."""
        atr = 1.0
        # Lower = 100 - 2.0 * 1.0 * 1 = 98.0
        # Create prices that drop to 97.0 at bar 3
        prices = pd.Series(
            [100.0, 99.5, 98.5, 97.0] + [97.0] * 96
        )

        result = labeler.label(prices, entry_idx=0, atr=atr, direction=1)

        assert result["label"] == -1
        assert result["barrier"] == "sl"
        assert result["exit_price"] <= 98.0

    def test_time_stop_long_positive_pnl(self, labeler: TripleBarrierLabeler):
        """Price stays between barriers until max_holding_bars -> label based on PnL."""
        atr = 1.0
        # Upper = 104.0, Lower = 98.0
        # Price drifts slightly up but never hits either barrier
        prices_data = [100.0]
        for i in range(1, 100):
            prices_data.append(100.0 + 0.05 * min(i, 30))  # Max +1.5, within barriers
        prices = pd.Series(prices_data)

        result = labeler.label(prices, entry_idx=0, atr=atr, direction=1)

        assert result["barrier"] == "time"
        # PnL is positive (price drifted up), so label = +1
        assert result["label"] == 1

    def test_time_stop_long_negative_pnl(self, labeler: TripleBarrierLabeler):
        """Time stop with negative PnL -> label=-1."""
        atr = 1.0
        # Price drifts slightly down but stays above SL
        prices_data = [100.0]
        for i in range(1, 100):
            prices_data.append(100.0 - 0.03 * min(i, 30))  # Max -0.9, above SL=98
        prices = pd.Series(prices_data)

        result = labeler.label(prices, entry_idx=0, atr=atr, direction=1)

        assert result["barrier"] == "time"
        assert result["label"] == -1

    def test_time_stop_flat_prices(self, labeler: TripleBarrierLabeler, flat_prices: pd.Series):
        """Flat prices: PnL = 0 -> time stop with label=0."""
        atr = 1.0
        result = labeler.label(flat_prices, entry_idx=0, atr=atr, direction=1)

        assert result["barrier"] == "time"
        assert result["label"] == 0

    def test_exit_idx_within_max_holding(self, labeler: TripleBarrierLabeler):
        """Exit index is always <= entry_idx + max_holding_bars."""
        atr = 1.0
        prices = pd.Series([100.0] * 100)

        result = labeler.label(prices, entry_idx=5, atr=atr, direction=1)

        assert result["exit_idx"] <= 5 + labeler.max_holding_bars

    def test_exit_idx_respects_series_end(self):
        """If series ends before max_holding_bars, exit at last available bar."""
        labeler = TripleBarrierLabeler(max_holding_bars=50)
        prices = pd.Series([100.0] * 20)  # Only 20 bars total

        result = labeler.label(prices, entry_idx=0, atr=1.0, direction=1)

        assert result["exit_idx"] <= len(prices) - 1


class TestTripleBarrierLabelerShort:
    """Test triple-barrier labeling for SHORT direction."""

    def test_take_profit_hit_short(self, labeler: TripleBarrierLabeler):
        """Price drops below upper barrier (which is inverted for short) -> label=+1."""
        atr = 1.0
        # For SHORT (direction=-1):
        #   upper = entry - tp_multiplier * atr * direction = 100 - 4.0 * 1 * (-1) = 104
        #   Wait, let me re-read the source:
        #   upper = entry_price + tp_multiplier * atr * direction
        #   upper = 100 + 4.0 * 1.0 * (-1) = 96.0
        #   lower = entry_price - sl_multiplier * atr * direction
        #   lower = 100 - 2.0 * 1.0 * (-1) = 102.0
        # SHORT: TP hit when price <= upper (96.0)
        prices = pd.Series(
            [100.0, 99.0, 97.0, 95.0] + [95.0] * 96
        )

        result = labeler.label(prices, entry_idx=0, atr=atr, direction=-1)

        assert result["label"] == 1
        assert result["barrier"] == "tp"

    def test_stop_loss_hit_short(self, labeler: TripleBarrierLabeler):
        """Price rises above lower barrier (for short = SL level) -> label=-1."""
        atr = 1.0
        # For SHORT: lower = 100 - 2.0 * 1.0 * (-1) = 102.0
        # SL hit when price >= lower (102.0)
        prices = pd.Series(
            [100.0, 101.0, 102.5, 103.0] + [103.0] * 96
        )

        result = labeler.label(prices, entry_idx=0, atr=atr, direction=-1)

        assert result["label"] == -1
        assert result["barrier"] == "sl"


class TestTripleBarrierLabelSeries:
    """Test label_series for multiple entries at once."""

    def test_label_series_multiple_entries(self, labeler: TripleBarrierLabeler):
        """label_series returns one result per entry."""
        # Build prices: flat then spike up at bar 20
        prices_data = [100.0] * 15 + [105.0] * 85
        prices = pd.Series(prices_data)

        entries = [0, 5, 10]
        atrs = [1.0, 1.0, 1.0]
        directions = [1, 1, 1]

        results = labeler.label_series(prices, entries, atrs, directions)

        assert len(results) == 3
        for r in results:
            assert "label" in r
            assert "exit_idx" in r
            assert "barrier" in r

    def test_label_series_mixed_directions(self, labeler: TripleBarrierLabeler):
        """label_series handles mixed LONG and SHORT entries."""
        prices = pd.Series([100.0] * 100)
        entries = [0, 5]
        atrs = [1.0, 1.0]
        directions = [1, -1]

        results = labeler.label_series(prices, entries, atrs, directions)

        assert len(results) == 2


# ---------------------------------------------------------------------------
# MetaLabelModel tests (T096-T097)
# ---------------------------------------------------------------------------


class TestMetaLabelModel:
    """Random Forest predict_probability and should_trade tests."""

    def test_predict_probability_returns_class_1_probs(self):
        """predict_probability returns P(profit) for each sample."""
        mock_rf = MagicMock()
        mock_rf.predict_proba.return_value = np.array([
            [0.30, 0.70],  # P(profit) = 0.70
            [0.60, 0.40],  # P(profit) = 0.40
            [0.10, 0.90],  # P(profit) = 0.90
        ])

        with patch("src.meta_labeling.model.RandomForestClassifier", return_value=mock_rf):
            from src.meta_labeling.model import MetaLabelModel

            model = MetaLabelModel()
            model.model = mock_rf
            model.is_fitted = True

            x_data = np.random.randn(3, 6)
            probs = model.predict_probability(x_data)

        assert probs.shape == (3,)
        assert probs[0] == pytest.approx(0.70)
        assert probs[1] == pytest.approx(0.40)
        assert probs[2] == pytest.approx(0.90)

    def test_should_trade_above_threshold(self):
        """should_trade returns True when P(profit) > 0.50."""
        mock_rf = MagicMock()
        mock_rf.predict_proba.return_value = np.array([
            [0.30, 0.70],  # 0.70 > 0.50 -> True
            [0.60, 0.40],  # 0.40 <= 0.50 -> False
            [0.49, 0.51],  # 0.51 > 0.50 -> True
            [0.50, 0.50],  # 0.50 == 0.50 -> False (strictly >)
        ])

        with patch("src.meta_labeling.model.RandomForestClassifier", return_value=mock_rf):
            from src.meta_labeling.model import MetaLabelModel

            model = MetaLabelModel()
            model.model = mock_rf
            model.is_fitted = True

            x_data = np.random.randn(4, 6)
            decisions = model.should_trade(x_data, threshold=0.50)

        assert decisions[0] is True or decisions[0] == True  # noqa: E712
        assert decisions[1] is False or decisions[1] == False  # noqa: E712
        assert decisions[2] is True or decisions[2] == True  # noqa: E712
        assert decisions[3] is False or decisions[3] == False  # noqa: E712

    def test_should_trade_custom_threshold(self):
        """should_trade respects custom threshold."""
        mock_rf = MagicMock()
        mock_rf.predict_proba.return_value = np.array([
            [0.30, 0.70],  # 0.70 > 0.65 -> True
            [0.40, 0.60],  # 0.60 < 0.65 -> False
        ])

        with patch("src.meta_labeling.model.RandomForestClassifier", return_value=mock_rf):
            from src.meta_labeling.model import MetaLabelModel

            model = MetaLabelModel()
            model.model = mock_rf
            model.is_fitted = True

            x_data = np.random.randn(2, 6)
            decisions = model.should_trade(x_data, threshold=0.65)

        assert decisions[0] == True  # noqa: E712
        assert decisions[1] == False  # noqa: E712

    def test_predict_probability_raises_when_not_fitted(self):
        """predict_probability raises RuntimeError if model not trained."""
        with patch("src.meta_labeling.model.RandomForestClassifier"):
            from src.meta_labeling.model import MetaLabelModel

            model = MetaLabelModel()
            # model.is_fitted is False by default

            with pytest.raises(RuntimeError, match="not fitted"):
                model.predict_probability(np.random.randn(1, 6))

    def test_train_sets_is_fitted(self):
        """train() sets is_fitted=True and returns metrics."""
        mock_rf = MagicMock()
        mock_rf.fit.return_value = None
        mock_rf.score.return_value = 0.85

        with patch("src.meta_labeling.model.RandomForestClassifier", return_value=mock_rf):
            from src.meta_labeling.model import MetaLabelModel

            model = MetaLabelModel()
            model.model = mock_rf

            x_data = np.random.randn(50, 6)
            y = np.array([1, -1] * 25)

            metrics = model.train(x_data, y)

        assert model.is_fitted is True
        assert "accuracy" in metrics
        assert metrics["accuracy"] == 0.85
        assert metrics["n_samples"] == 50

    def test_train_converts_labels_to_binary(self):
        """train() converts labels: +1 -> 1, -1 -> 0."""
        mock_rf = MagicMock()
        mock_rf.score.return_value = 0.80

        with patch("src.meta_labeling.model.RandomForestClassifier", return_value=mock_rf):
            from src.meta_labeling.model import MetaLabelModel

            model = MetaLabelModel()
            model.model = mock_rf

            x_data = np.random.randn(10, 6)
            y = np.array([1, -1, 1, 1, -1, 1, -1, -1, 1, -1])

            model.train(x_data, y)

            # Verify fit was called with binary labels
            call_args = mock_rf.fit.call_args
            y_binary = call_args[0][1]
            assert set(np.unique(y_binary)).issubset({0, 1})
            assert y_binary[0] == 1   # +1 -> 1
            assert y_binary[1] == 0   # -1 -> 0

    def test_feature_names_default(self):
        """Default feature names match expected set."""
        with patch("src.meta_labeling.model.RandomForestClassifier"):
            from src.meta_labeling.model import MetaLabelModel

            model = MetaLabelModel()

        expected = ["rsi_14", "bb_position", "macd_histogram",
                    "hour_of_day", "vrp_zscore", "volume_delta"]
        assert model.feature_names == expected


# ---------------------------------------------------------------------------
# SHAPAnalyzer tests (T097)
# ---------------------------------------------------------------------------


class TestSHAPAnalyzer:
    """SHAP feature importance: features with mean |SHAP| < 0.01 flagged for removal."""

    def test_features_below_threshold_flagged_for_removal(self):
        """Features with mean |SHAP| < 0.01 are in features_to_remove."""
        mock_model = MagicMock()
        mock_model.model = MagicMock()

        # Mock shap.TreeExplainer
        mock_explainer = MagicMock()
        # SHAP values: 4 samples, 3 features
        # Feature 0: high importance (mean |SHAP| = 0.5)
        # Feature 1: high importance (mean |SHAP| = 0.3)
        # Feature 2: low importance (mean |SHAP| = 0.005, below 0.01 threshold)
        shap_values = np.array([
            [0.5, 0.3, 0.005],
            [0.4, 0.2, -0.005],
            [0.6, 0.4, 0.003],
            [0.5, 0.3, -0.007],
        ])
        mock_explainer.shap_values.return_value = shap_values

        mock_shap = MagicMock()
        mock_shap.TreeExplainer.return_value = mock_explainer
        with patch.dict(sys.modules, {"shap": mock_shap}):
            from src.meta_labeling.shap_analysis import SHAPAnalyzer

            analyzer = SHAPAnalyzer(mock_model)
            x_data = np.random.randn(4, 3)
            feature_names = ["rsi_14", "bb_position", "hour_of_day"]

            result = analyzer.analyze(x_data, feature_names)

        assert "hour_of_day" in result["features_to_remove"]
        assert "rsi_14" not in result["features_to_remove"]
        assert "bb_position" not in result["features_to_remove"]

    def test_no_features_flagged_when_all_important(self):
        """If all features have mean |SHAP| >= 0.01, none are flagged."""
        mock_model = MagicMock()
        mock_model.model = MagicMock()

        mock_explainer = MagicMock()
        shap_values = np.array([
            [0.5, 0.3, 0.05],
            [0.4, 0.2, 0.04],
            [0.6, 0.4, 0.06],
            [0.5, 0.3, 0.03],
        ])
        mock_explainer.shap_values.return_value = shap_values

        mock_shap = MagicMock()
        mock_shap.TreeExplainer.return_value = mock_explainer
        with patch.dict(sys.modules, {"shap": mock_shap}):
            from src.meta_labeling.shap_analysis import SHAPAnalyzer

            analyzer = SHAPAnalyzer(mock_model)
            x_data = np.random.randn(4, 3)
            feature_names = ["rsi_14", "bb_position", "vrp_zscore"]

            result = analyzer.analyze(x_data, feature_names)

        assert result["features_to_remove"] == []

    def test_all_features_flagged_when_all_unimportant(self):
        """If all features have mean |SHAP| < 0.01, all are flagged."""
        mock_model = MagicMock()
        mock_model.model = MagicMock()

        mock_explainer = MagicMock()
        shap_values = np.array([
            [0.005, 0.003, 0.001],
            [0.004, 0.002, 0.001],
            [0.006, 0.004, 0.001],
            [0.005, 0.003, 0.001],
        ])
        mock_explainer.shap_values.return_value = shap_values

        mock_shap = MagicMock()
        mock_shap.TreeExplainer.return_value = mock_explainer
        with patch.dict(sys.modules, {"shap": mock_shap}):
            from src.meta_labeling.shap_analysis import SHAPAnalyzer

            analyzer = SHAPAnalyzer(mock_model)
            x_data = np.random.randn(4, 3)
            feature_names = ["feat_a", "feat_b", "feat_c"]

            result = analyzer.analyze(x_data, feature_names)

        assert set(result["features_to_remove"]) == {"feat_a", "feat_b", "feat_c"}

    def test_feature_importance_dict(self):
        """Result includes feature_importance dict mapping feature name to mean |SHAP|."""
        mock_model = MagicMock()
        mock_model.model = MagicMock()

        mock_explainer = MagicMock()
        shap_values = np.array([
            [0.5, -0.3],
            [0.5, -0.3],
        ])
        mock_explainer.shap_values.return_value = shap_values

        mock_shap = MagicMock()
        mock_shap.TreeExplainer.return_value = mock_explainer
        with patch.dict(sys.modules, {"shap": mock_shap}):
            from src.meta_labeling.shap_analysis import SHAPAnalyzer

            analyzer = SHAPAnalyzer(mock_model)
            x_data = np.random.randn(2, 2)
            feature_names = ["feat_a", "feat_b"]

            result = analyzer.analyze(x_data, feature_names)

        assert result["feature_importance"]["feat_a"] == pytest.approx(0.5)
        assert result["feature_importance"]["feat_b"] == pytest.approx(0.3)

    def test_shap_values_returned_in_result(self):
        """Result includes shap_values array."""
        mock_model = MagicMock()
        mock_model.model = MagicMock()

        mock_explainer = MagicMock()
        shap_values = np.array([
            [0.1, 0.2],
            [0.3, 0.4],
        ])
        mock_explainer.shap_values.return_value = shap_values

        mock_shap = MagicMock()
        mock_shap.TreeExplainer.return_value = mock_explainer
        with patch.dict(sys.modules, {"shap": mock_shap}):
            from src.meta_labeling.shap_analysis import SHAPAnalyzer

            analyzer = SHAPAnalyzer(mock_model)
            x_data = np.random.randn(2, 2)

            result = analyzer.analyze(x_data, ["a", "b"])

        assert result["shap_values"].shape == (2, 2)

    def test_binary_classification_list_format(self):
        """When shap_values is a list (binary classification), class 1 values are used."""
        mock_model = MagicMock()
        mock_model.model = MagicMock()

        mock_explainer = MagicMock()
        # Binary classification: shap returns list of [class_0_vals, class_1_vals]
        class_0_vals = np.array([
            [-0.5, -0.3],
            [-0.4, -0.2],
        ])
        class_1_vals = np.array([
            [0.5, 0.3],
            [0.4, 0.2],
        ])
        mock_explainer.shap_values.return_value = [class_0_vals, class_1_vals]

        mock_shap = MagicMock()
        mock_shap.TreeExplainer.return_value = mock_explainer
        with patch.dict(sys.modules, {"shap": mock_shap}):
            from src.meta_labeling.shap_analysis import SHAPAnalyzer

            analyzer = SHAPAnalyzer(mock_model)
            x_data = np.random.randn(2, 2)
            feature_names = ["feat_a", "feat_b"]

            result = analyzer.analyze(x_data, feature_names)

        # Should use class_1_vals (profit class)
        assert result["feature_importance"]["feat_a"] == pytest.approx(0.45)
        assert result["feature_importance"]["feat_b"] == pytest.approx(0.25)

    def test_analyze_per_regime_filters_small_samples(self):
        """analyze_per_regime skips regimes with fewer than 10 samples."""
        mock_model = MagicMock()
        mock_model.model = MagicMock()

        mock_explainer = MagicMock()
        shap_values = np.array([[0.1, 0.2]] * 20)
        mock_explainer.shap_values.return_value = shap_values

        mock_shap = MagicMock()
        mock_shap.TreeExplainer.return_value = mock_explainer
        with patch.dict(sys.modules, {"shap": mock_shap}):
            from src.meta_labeling.shap_analysis import SHAPAnalyzer

            analyzer = SHAPAnalyzer(mock_model)

            x_data = np.random.randn(20, 2)
            # 15 samples in regime "trending", 5 in regime "ranging" (< 10, skipped)
            regimes = np.array(["trending"] * 15 + ["ranging"] * 5)

            results = analyzer.analyze_per_regime(x_data, regimes, ["feat_a", "feat_b"])

        assert "trending" in results
        assert "ranging" not in results  # Skipped because only 5 samples
