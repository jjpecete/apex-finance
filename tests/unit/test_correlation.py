"""Tests for CorrelationBreaker - circuit breaker and PCA concentration (T059).

Covers:
  - Low pairwise correlation -> no reduction (factor = 1.0).
  - High pairwise correlation -> 30% reduction (factor = 0.70).
  - High PCA concentration (1st PC > 50%) -> 40% reduction (factor = 0.60).
  - Both triggers -> combined factor = 0.70 * 0.60 = 0.42.
"""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import patch

import numpy as np
import pytest

from src.risk.correlation import CorrelationBreaker

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def breaker() -> CorrelationBreaker:
    return CorrelationBreaker(
        window=21,
        pairwise_threshold=0.70,
        pca_threshold=0.50,
        pairwise_reduction=0.30,
        pca_reduction=0.40,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestPairwiseCorrelation:
    def test_low_correlation_no_reduction(self, breaker: CorrelationBreaker):
        """Pairwise correlation < 0.70 -> factor = 1.0 (no reduction)."""
        # Uncorrelated series
        np.random.seed(42)
        strategy_returns = {
            "strategy_a": list(np.random.normal(0, 0.01, 50)),
            "strategy_b": list(np.random.normal(0, 0.01, 50)),
        }

        # Verify correlation is indeed low
        pairwise = breaker.calculate_pairwise(strategy_returns)
        for _pair, corr in pairwise.items():
            assert corr < 0.70, f"Expected low correlation, got {corr}"

        # Mock PCA to be below threshold so only pairwise is tested
        with patch.object(breaker, "calculate_pca_concentration", return_value=0.40):
            factor = breaker.get_reduction_factor(strategy_returns)
        assert factor == Decimal("1")

    def test_high_pairwise_correlation(self, breaker: CorrelationBreaker):
        """Pairwise correlation > 0.70 -> 30% reduction (factor = 0.70)."""
        # Identical series -> correlation = 1.0
        base = [0.01, -0.005, 0.008, -0.003, 0.006, 0.002] * 10
        strategy_returns = {
            "strategy_a": base,
            "strategy_b": base,
        }

        pairwise = breaker.calculate_pairwise(strategy_returns)
        for _pair, corr in pairwise.items():
            assert corr > 0.70

        # When both pairwise AND PCA can trigger, isolate pairwise by
        # mocking PCA to be below threshold.
        with patch.object(breaker, "calculate_pca_concentration", return_value=0.40):
            factor = breaker.get_reduction_factor(strategy_returns)

        assert factor == Decimal("0.7")


class TestPCAConcentration:
    def test_high_pca_concentration(self, breaker: CorrelationBreaker):
        """1st PC > 50% -> 40% reduction (factor = 0.60)."""
        # Identical returns -> 1st PC explains ~100% variance
        base = [0.01, -0.005, 0.008, -0.003, 0.006, 0.002] * 10
        strategy_returns = {
            "strategy_a": base,
            "strategy_b": base,
        }

        pca_ratio = breaker.calculate_pca_concentration(strategy_returns)
        assert pca_ratio > 0.50

        # Isolate PCA by mocking pairwise to be below threshold
        with patch.object(breaker, "calculate_pairwise", return_value={}):
            factor = breaker.get_reduction_factor(strategy_returns)

        assert factor == Decimal("0.6")


class TestBothTriggers:
    def test_both_triggers(self, breaker: CorrelationBreaker):
        """Pairwise > 0.70 AND 1st PC > 50% -> factor = 0.70 * 0.60 = 0.42."""
        # Identical returns trigger both
        base = [0.01, -0.005, 0.008, -0.003, 0.006, 0.002] * 10
        strategy_returns = {
            "strategy_a": base,
            "strategy_b": base,
        }

        factor = breaker.get_reduction_factor(strategy_returns)

        expected = Decimal("0.7") * Decimal("0.6")  # 0.42
        assert factor == expected
