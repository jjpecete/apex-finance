"""Primary regime detector using ADX + DI + BB Width (T038).

Purely rule-based, deterministic regime classification.  No machine learning
or training involved -- same inputs always yield the same regime and
confidence output.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    import pandas as pd

logger = structlog.get_logger("apex.data.regime")


# ---------------------------------------------------------------------------
# Regime labels
# ---------------------------------------------------------------------------

REGIME_TRENDING: str = "TRENDING"
REGIME_RANGING: str = "RANGING"
REGIME_VOLATILE: str = "VOLATILE"
REGIME_UNCERTAIN: str = "UNCERTAIN"


# ---------------------------------------------------------------------------
# Detector
# ---------------------------------------------------------------------------


class ADXRegimeDetector:
    """Rule-based regime detector using ADX, DI+/DI-, and BB Width.

    Decision rules (evaluated top-to-bottom, first match wins):

    1. **TRENDING** -- ADX > 25 AND |DI+ - DI-| > 10 AND BB Width pct < 70
    2. **RANGING**  -- ADX < 20 AND BB Width pct < 40
    3. **VOLATILE** -- BB Width pct > 80 AND atr_ratio > 1.5
    4. **UNCERTAIN** -- everything else (confidence = 0.5)
    """

    def __init__(self) -> None:
        # Track the previous regime to detect transitions.
        self._previous_regime: str | None = None

    def detect(
        self,
        adx: float,
        di_plus: float,
        di_minus: float,
        bb_width_pct: float,
        atr_ratio: float = 1.0,
    ) -> tuple[str, float]:
        """Classify the current market regime.

        Parameters
        ----------
        adx:
            ADX value (0-100 scale).
        di_plus:
            DI+ value.
        di_minus:
            DI- value.
        bb_width_pct:
            Bollinger Band Width as a percentile (0-100).
        atr_ratio:
            Current ATR divided by its historical average (default 1.0).

        Returns
        -------
        tuple[str, float]
            ``(regime, confidence)`` where regime is one of ``TRENDING``,
            ``RANGING``, ``VOLATILE``, ``UNCERTAIN`` and confidence is
            in [0, 1].
        """
        di_spread = abs(di_plus - di_minus)

        # Rule 1: TRENDING
        if adx > 25 and di_spread > 10 and bb_width_pct < 70:
            # Confidence scales linearly with ADX from 25 to 60
            confidence = min(1.0, max(0.5, (adx - 25) / (60 - 25) + 0.5))
            regime = REGIME_TRENDING

        # Rule 2: RANGING
        elif adx < 20 and bb_width_pct < 40:
            # Confidence is higher when ADX is very low
            confidence = min(1.0, max(0.5, (20 - adx) / 20 + 0.5))
            regime = REGIME_RANGING

        # Rule 3: VOLATILE
        elif bb_width_pct > 80 and atr_ratio > 1.5:
            # Confidence scales with BB Width percentile
            confidence = min(1.0, max(0.5, (bb_width_pct - 80) / 20 + 0.5))
            regime = REGIME_VOLATILE

        # Rule 4: UNCERTAIN
        else:
            confidence = 0.5
            regime = REGIME_UNCERTAIN

        logger.debug(
            "regime_detected",
            regime=regime,
            confidence=confidence,
            adx=adx,
            di_plus=di_plus,
            di_minus=di_minus,
            di_spread=di_spread,
            bb_width_pct=bb_width_pct,
            atr_ratio=atr_ratio,
        )

        # Log regime transitions so operators can track state changes.
        if self._previous_regime is not None and regime != self._previous_regime:
            logger.warning(
                "regime_transition",
                previous_regime=self._previous_regime,
                new_regime=regime,
                confidence=confidence,
                adx=adx,
                bb_width_pct=bb_width_pct,
                atr_ratio=atr_ratio,
            )
        self._previous_regime = regime

        return regime, confidence

    def detect_from_indicators(
        self,
        indicators_df: pd.DataFrame,
    ) -> tuple[str, float]:
        """Convenience method to extract values from an indicators DataFrame.

        Reads the last row of *indicators_df* and delegates to
        :meth:`detect`.  Expected columns: ``adx_14``, ``di_plus``,
        ``di_minus``, ``bb_width``, ``atr_14``.

        Parameters
        ----------
        indicators_df:
            DataFrame produced by :func:`src.data.indicators.calculate_all`.

        Returns
        -------
        tuple[str, float]
            ``(regime, confidence)``.
        """
        last = indicators_df.iloc[-1]

        adx = float(last["adx_14"])
        di_plus = float(last["di_plus"])
        di_minus = float(last["di_minus"])

        # BB Width percentile: rank the current bb_width within the series
        bb_width_series = indicators_df["bb_width"].dropna()
        current_bb_width = float(last["bb_width"])
        bb_width_pct = (
            (bb_width_series < current_bb_width).sum() / len(bb_width_series)
        ) * 100

        # ATR ratio: current ATR / mean ATR
        atr_series = indicators_df["atr_14"].dropna()
        current_atr = float(last["atr_14"])
        mean_atr = float(atr_series.mean())
        atr_ratio = current_atr / mean_atr if mean_atr > 0 else 1.0

        logger.debug(
            "regime_detect_from_indicators",
            adx=adx,
            di_plus=di_plus,
            di_minus=di_minus,
            bb_width_pct=bb_width_pct,
            atr_ratio=atr_ratio,
        )
        return self.detect(adx, di_plus, di_minus, bb_width_pct, atr_ratio)
