"""Unit tests for economic surprise calculator (T028).

Tests the surprise calculation functions, event tier classification,
significance thresholds, and historical standard deviation computation.
"""

from __future__ import annotations

import math

import pytest

from src.data.surprise import (
    calculate_historical_std,
    calculate_surprise,
    classify_event_tier,
    get_surprise_direction,
    get_surprise_threshold,
    is_significant_surprise,
)

# ---------------------------------------------------------------------------
# Surprise calculation
# ---------------------------------------------------------------------------


class TestSurpriseCalculation:
    """Tests for calculate_surprise."""

    def test_positive_surprise(self) -> None:
        """Actual > forecast produces a positive surprise."""
        surprise = calculate_surprise(
            actual=250.0,
            forecast=200.0,
            historical_std=25.0,
        )
        assert surprise > 0, f"Expected positive surprise, got {surprise}"
        assert surprise == pytest.approx(2.0, abs=1e-10)

    def test_negative_surprise(self) -> None:
        """Actual < forecast produces a negative surprise."""
        surprise = calculate_surprise(
            actual=180.0,
            forecast=200.0,
            historical_std=25.0,
        )
        assert surprise < 0, f"Expected negative surprise, got {surprise}"
        assert surprise == pytest.approx(-0.8, abs=1e-10)

    def test_standardized_surprise(self) -> None:
        """Standardized surprise = (actual - forecast) / std."""
        surprise = calculate_surprise(
            actual=110.0,
            forecast=100.0,
            historical_std=5.0,
        )
        expected = (110.0 - 100.0) / 5.0  # = 2.0
        assert surprise == pytest.approx(expected, abs=1e-10)

    def test_zero_surprise(self) -> None:
        """Actual == forecast produces zero surprise."""
        surprise = calculate_surprise(
            actual=200.0,
            forecast=200.0,
            historical_std=25.0,
        )
        assert surprise == pytest.approx(0.0, abs=1e-10)

    def test_invalid_std_raises(self) -> None:
        """Zero or negative historical_std should raise ValueError."""
        with pytest.raises(ValueError, match="positive"):
            calculate_surprise(actual=100.0, forecast=90.0, historical_std=0.0)

        with pytest.raises(ValueError, match="positive"):
            calculate_surprise(actual=100.0, forecast=90.0, historical_std=-1.0)


# ---------------------------------------------------------------------------
# Surprise direction
# ---------------------------------------------------------------------------


class TestSurpriseDirection:
    """Tests for get_surprise_direction."""

    def test_positive_direction(self) -> None:
        direction = get_surprise_direction(1.5)
        assert direction == "POSITIVE"

    def test_negative_direction(self) -> None:
        direction = get_surprise_direction(-0.8)
        assert direction == "NEGATIVE"

    def test_zero_is_positive(self) -> None:
        direction = get_surprise_direction(0.0)
        assert direction == "POSITIVE"


# ---------------------------------------------------------------------------
# Event tier classification
# ---------------------------------------------------------------------------


class TestEventTierClassification:
    """Tests for classify_event_tier."""

    def test_tier1_classification(self) -> None:
        """FOMC, NFP, and ECB should be classified as Tier 1."""
        assert classify_event_tier("FOMC") == 1
        assert classify_event_tier("NFP") == 1
        assert classify_event_tier("ECB") == 1
        assert classify_event_tier("Non-Farm Payrolls") == 1
        assert classify_event_tier("ECB_RATE_DECISION") == 1

    def test_tier2_classification(self) -> None:
        """CPI, PMI, Retail Sales, GDP should be classified as Tier 2."""
        assert classify_event_tier("CPI") == 2
        assert classify_event_tier("PMI") == 2
        assert classify_event_tier("Retail Sales") == 2
        assert classify_event_tier("GDP") == 2
        assert classify_event_tier("RETAIL_SALES") == 2

    def test_unknown_event(self) -> None:
        """Unknown events should be classified as Tier 0."""
        assert classify_event_tier("UNKNOWN_EVENT") == 0
        assert classify_event_tier("Random") == 0


# ---------------------------------------------------------------------------
# Surprise thresholds
# ---------------------------------------------------------------------------


class TestSurpriseThreshold:
    """Tests for get_surprise_threshold."""

    def test_tier1_threshold(self) -> None:
        """Tier 1 threshold should be 0.75 SD."""
        assert get_surprise_threshold(1) == pytest.approx(0.75)

    def test_tier2_threshold(self) -> None:
        """Tier 2 threshold should be 1.0 SD."""
        assert get_surprise_threshold(2) == pytest.approx(1.0)

    def test_unknown_tier_threshold(self) -> None:
        """Unknown tier should return inf (never significant)."""
        assert get_surprise_threshold(0) == math.inf
        assert get_surprise_threshold(99) == math.inf


# ---------------------------------------------------------------------------
# Significance check
# ---------------------------------------------------------------------------


class TestSignificanceCheck:
    """Tests for is_significant_surprise."""

    def test_significance_check_tier1_significant(self) -> None:
        """|surprise| > 0.75 for Tier 1 should be significant."""
        assert is_significant_surprise(surprise=1.0, tier=1) is True
        assert is_significant_surprise(surprise=-1.0, tier=1) is True

    def test_significance_check_tier1_not_significant(self) -> None:
        """|surprise| <= 0.75 for Tier 1 should not be significant."""
        assert is_significant_surprise(surprise=0.5, tier=1) is False
        assert is_significant_surprise(surprise=0.75, tier=1) is False

    def test_significance_check_tier2_significant(self) -> None:
        """|surprise| > 1.0 for Tier 2 should be significant."""
        assert is_significant_surprise(surprise=1.5, tier=2) is True
        assert is_significant_surprise(surprise=-1.5, tier=2) is True

    def test_significance_check_tier2_not_significant(self) -> None:
        """|surprise| <= 1.0 for Tier 2 should not be significant."""
        assert is_significant_surprise(surprise=0.8, tier=2) is False
        assert is_significant_surprise(surprise=1.0, tier=2) is False

    def test_significance_check_unknown_tier(self) -> None:
        """Unknown tier (threshold=inf) should never be significant."""
        assert is_significant_surprise(surprise=100.0, tier=0) is False


# ---------------------------------------------------------------------------
# Historical standard deviation
# ---------------------------------------------------------------------------


class TestHistoricalStd:
    """Tests for calculate_historical_std."""

    def test_historical_std(self) -> None:
        """Verify standard deviation calculation against known values."""
        # Known dataset: [2, 4, 4, 4, 5, 5, 7, 9]
        # Population std = 2.0, Sample std = sqrt(32/7) = ~2.138
        values = [2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
        std = calculate_historical_std(values, window=20)

        # Sample std of the full list
        n = len(values)
        mean = sum(values) / n
        expected_std = math.sqrt(sum((x - mean) ** 2 for x in values) / (n - 1))

        assert std == pytest.approx(expected_std, abs=1e-10)

    def test_historical_std_windowed(self) -> None:
        """Window parameter should only use the last N values."""
        values = [1.0, 2.0, 3.0, 100.0, 4.0, 5.0, 6.0]
        # Window=3 should use [4.0, 5.0, 6.0]
        std = calculate_historical_std(values, window=3)

        subset = [4.0, 5.0, 6.0]
        n = len(subset)
        mean = sum(subset) / n
        expected = math.sqrt(sum((x - mean) ** 2 for x in subset) / (n - 1))

        assert std == pytest.approx(expected, abs=1e-10)

    def test_historical_std_too_few_values(self) -> None:
        """Fewer than 2 values should raise ValueError."""
        with pytest.raises(ValueError, match="at least 2"):
            calculate_historical_std([1.0], window=20)

        with pytest.raises(ValueError, match="at least 2"):
            calculate_historical_std([], window=20)
