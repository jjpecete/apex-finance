"""Unit tests for ADX + DI + BB Width regime detector (T025).

Tests the ADXRegimeDetector with known input combinations to verify
that regime classification and confidence scaling follow the documented
decision rules.
"""

from __future__ import annotations

import pytest

from src.regime.adx_detector import (
    REGIME_RANGING,
    REGIME_TRENDING,
    REGIME_UNCERTAIN,
    REGIME_VOLATILE,
    ADXRegimeDetector,
)

# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------


@pytest.fixture()
def detector() -> ADXRegimeDetector:
    """Create a fresh ADXRegimeDetector instance."""
    return ADXRegimeDetector()


# ---------------------------------------------------------------------------
# Core regime classification
# ---------------------------------------------------------------------------


class TestTrendingRegime:
    """Rule 1: TRENDING -- ADX > 25 AND |DI+ - DI-| > 10 AND BB Width pct < 70."""

    def test_trending_regime(self, detector: ADXRegimeDetector) -> None:
        """ADX=30, |DI+-DI-|=15, BB Width pct=50 should produce TRENDING."""
        regime, confidence = detector.detect(
            adx=30.0,
            di_plus=35.0,
            di_minus=20.0,  # |35-20| = 15 > 10
            bb_width_pct=50.0,
        )
        assert regime == REGIME_TRENDING
        assert 0.5 <= confidence <= 1.0

    def test_trending_requires_di_separation(self, detector: ADXRegimeDetector) -> None:
        """ADX=30 but |DI+-DI-|=5 (< 10) should NOT produce TRENDING.

        The DI spread must exceed 10 for a trending classification.
        """
        regime, _confidence = detector.detect(
            adx=30.0,
            di_plus=22.0,
            di_minus=17.0,  # |22-17| = 5 < 10
            bb_width_pct=50.0,
        )
        assert regime != REGIME_TRENDING, (
            f"Expected non-TRENDING with DI spread=5, got {regime}"
        )

    def test_trending_rejected_when_bb_width_too_high(
        self, detector: ADXRegimeDetector
    ) -> None:
        """ADX=30, DI spread=15, but BB Width pct=75 (>= 70) should NOT be TRENDING."""
        regime, _ = detector.detect(
            adx=30.0,
            di_plus=35.0,
            di_minus=20.0,
            bb_width_pct=75.0,
        )
        assert regime != REGIME_TRENDING


class TestRangingRegime:
    """Rule 2: RANGING -- ADX < 20 AND BB Width pct < 40."""

    def test_ranging_regime(self, detector: ADXRegimeDetector) -> None:
        """ADX=15, BB Width pct=30 should produce RANGING."""
        regime, confidence = detector.detect(
            adx=15.0,
            di_plus=18.0,
            di_minus=16.0,
            bb_width_pct=30.0,
        )
        assert regime == REGIME_RANGING
        assert 0.5 <= confidence <= 1.0


class TestVolatileRegime:
    """Rule 3: VOLATILE -- BB Width pct > 80 AND atr_ratio > 1.5."""

    def test_volatile_regime(self, detector: ADXRegimeDetector) -> None:
        """BB Width pct=85, ATR ratio=2.0 should produce VOLATILE."""
        regime, confidence = detector.detect(
            adx=22.0,
            di_plus=18.0,
            di_minus=16.0,
            bb_width_pct=85.0,
            atr_ratio=2.0,
        )
        assert regime == REGIME_VOLATILE
        assert 0.5 <= confidence <= 1.0


class TestUncertainRegime:
    """Rule 4: UNCERTAIN -- everything that doesn't match rules 1-3."""

    def test_uncertain_regime(self, detector: ADXRegimeDetector) -> None:
        """ADX=22, BB Width pct=55 falls into no specific rule -> UNCERTAIN."""
        regime, confidence = detector.detect(
            adx=22.0,
            di_plus=18.0,
            di_minus=16.0,
            bb_width_pct=55.0,
        )
        assert regime == REGIME_UNCERTAIN
        assert confidence == 0.5


# ---------------------------------------------------------------------------
# Confidence scaling
# ---------------------------------------------------------------------------


class TestConfidenceScaling:
    """Verify that confidence scales according to the documented rules."""

    def test_confidence_scaling_trending(self, detector: ADXRegimeDetector) -> None:
        """Higher ADX should produce higher confidence for TRENDING regime.

        Confidence formula: min(1.0, max(0.5, (adx - 25) / 35 + 0.5))
        ADX=30 -> ~0.643, ADX=50 -> ~1.214 capped at 1.0
        """
        _, conf_low = detector.detect(
            adx=30.0, di_plus=35.0, di_minus=20.0, bb_width_pct=50.0
        )
        _, conf_high = detector.detect(
            adx=50.0, di_plus=35.0, di_minus=20.0, bb_width_pct=50.0
        )

        assert conf_high > conf_low, (
            f"Higher ADX should yield higher confidence: {conf_high} vs {conf_low}"
        )

    def test_confidence_scaling_ranging(self, detector: ADXRegimeDetector) -> None:
        """Lower ADX should produce higher confidence for RANGING regime.

        Confidence formula: min(1.0, max(0.5, (20 - adx) / 20 + 0.5))
        """
        _, conf_low_adx = detector.detect(
            adx=5.0, di_plus=10.0, di_minus=8.0, bb_width_pct=30.0
        )
        _, conf_high_adx = detector.detect(
            adx=18.0, di_plus=10.0, di_minus=8.0, bb_width_pct=30.0
        )

        assert conf_low_adx > conf_high_adx, (
            f"Lower ADX should yield higher RANGING confidence: "
            f"{conf_low_adx} vs {conf_high_adx}"
        )


# ---------------------------------------------------------------------------
# Determinism
# ---------------------------------------------------------------------------


class TestRegimeDeterminism:
    """Same inputs must produce the same regime and confidence."""

    def test_determinism(self, detector: ADXRegimeDetector) -> None:
        """Calling detect twice with identical arguments produces identical output."""
        args = dict(
            adx=30.0,
            di_plus=35.0,
            di_minus=20.0,
            bb_width_pct=50.0,
            atr_ratio=1.2,
        )
        result_1 = detector.detect(**args)
        result_2 = detector.detect(**args)

        assert result_1 == result_2, (
            f"Determinism violated: {result_1} != {result_2}"
        )
