"""Strategy A -- Trend-Following: Donchian breakout + ADX + macro + COT (T041).

Entry conditions (ALL must be true):
  1. Regime = TRENDING (ADX > 25)
  2. Price breaks above Donchian(20) high -> LONG, below low -> SHORT
  3. Macro score aligns (rate differential supports direction)
  4. COT net speculative percentile NOT in extreme contrarian territory
     (not top/bottom 10%)

Exit rules:
  - SL: 2x ATR from entry
  - TP: 4x ATR from entry
  - Time stop: 5 days
  - Trailing stop: 1x ATR trail activated after 2x ATR profit achieved

Min R:R = 1:2 | Vol target = 4%
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

import structlog

from src.config.settings import StrategyAConfig
from src.interfaces.signals import ComponentScores, RegimeType, SignalDirection
from src.interfaces.strategies import CandidateSignal
from src.strategies.base import BaseStrategy

if TYPE_CHECKING:
    from src.interfaces.data import DataSnapshot

log = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Contrarian-percentile boundaries for COT filter
# ---------------------------------------------------------------------------
_COT_CONTRARIAN_LOW = Decimal("10")   # bottom 10th percentile
_COT_CONTRARIAN_HIGH = Decimal("90")  # top 90th percentile


class TrendFollowingStrategy(BaseStrategy):
    """Donchian(20) breakout with ADX / macro / COT confirmation."""

    def __init__(self, config: StrategyAConfig | None = None) -> None:
        self._cfg = config or StrategyAConfig()

    # ------------------------------------------------------------------
    # BaseStrategy interface
    # ------------------------------------------------------------------

    def get_name(self) -> str:
        return "trend_following"

    def get_regime_filter(self) -> list[RegimeType]:
        return [RegimeType.TRENDING]

    def get_min_rr(self) -> Decimal:
        return Decimal(str(self._cfg.min_rr))

    # ------------------------------------------------------------------
    # Core evaluation
    # ------------------------------------------------------------------

    def evaluate(self, snapshot: DataSnapshot) -> CandidateSignal | None:
        """Check all four entry conditions and build a CandidateSignal."""
        indicators = snapshot.indicators
        macro = snapshot.macro
        sentiment = snapshot.sentiment

        # -- Pre-flight: required indicators must be present ---------------
        if indicators.donchian_high is None or indicators.donchian_low is None:
            log.debug("trend_following.missing_donchian")
            return None
        if indicators.adx_14 is None:
            log.debug("trend_following.missing_adx")
            return None
        if indicators.atr_14 is None:
            log.debug("trend_following.missing_atr")
            return None

        # -- Condition 1: ADX confirms trending environment ----------------
        adx_threshold = Decimal(str(self._cfg.adx_threshold))
        if indicators.adx_14 < adx_threshold:
            log.debug(
                "trend_following.adx_below_threshold",
                adx=str(indicators.adx_14),
                threshold=str(adx_threshold),
            )
            return None

        # -- Condition 2: Donchian breakout direction ----------------------
        current_close = snapshot.ohlcv_h4[-1].close
        direction = self._detect_breakout(
            current_close, indicators.donchian_high, indicators.donchian_low
        )
        if direction is None:
            return None

        # -- Condition 3: Macro alignment ----------------------------------
        if not self._macro_aligns(direction, macro.rate_differential):
            log.debug(
                "trend_following.macro_misaligned",
                direction=direction.value,
                rate_diff=str(macro.rate_differential),
            )
            return None

        # -- Condition 4: COT not in extreme contrarian territory ----------
        if not self._cot_filter(sentiment.cot_net_spec_pct_52w):
            log.debug(
                "trend_following.cot_contrarian",
                cot_pct=str(sentiment.cot_net_spec_pct_52w),
            )
            return None

        # -- Build candidate -----------------------------------------------
        entry_price = current_close
        atr = indicators.atr_14

        stop_loss = self._calculate_stop_loss(
            entry_price, direction, atr, self._cfg.sl_atr_multiplier
        )
        take_profit = self._calculate_take_profit(
            entry_price, direction, atr, self._cfg.tp_atr_multiplier
        )

        # Component scores
        technical_score = self._score_technical(indicators.adx_14, adx_threshold)
        macro_score = self._score_macro(macro.rate_differential, direction)
        sentiment_score = self._score_sentiment(sentiment.cot_net_spec_pct_52w, direction)
        cross_asset_score = self._score_cross_asset(snapshot)

        component_scores = ComponentScores(
            technical=technical_score,
            macro=macro_score,
            sentiment=sentiment_score,
            cross_asset=cross_asset_score,
            meta_label=Decimal("0"),
            llm_modulation=Decimal("0"),
        )

        # Aggregate strength (weighted average)
        strength = (
            technical_score * Decimal("0.30")
            + macro_score * Decimal("0.30")
            + sentiment_score * Decimal("0.20")
            + cross_asset_score * Decimal("0.20")
        )

        log.info(
            "trend_following.candidate",
            direction=direction.value,
            entry=str(entry_price),
            sl=str(stop_loss),
            tp=str(take_profit),
            strength=str(strength),
        )

        return CandidateSignal(
            direction=direction,
            entry_price=entry_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            strength=strength,
            component_scores=component_scores,
            strategy_id=self.get_name(),
            timeframe="H4",
        )

    # ------------------------------------------------------------------
    # Condition helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _detect_breakout(
        close: Decimal,
        donchian_high: Decimal,
        donchian_low: Decimal,
    ) -> SignalDirection | None:
        """Return LONG on upper breakout, SHORT on lower, else None."""
        if close >= donchian_high:
            return SignalDirection.LONG
        if close <= donchian_low:
            return SignalDirection.SHORT
        return None

    @staticmethod
    def _macro_aligns(
        direction: SignalDirection,
        rate_differential: Decimal | None,
    ) -> bool:
        """Check that the rate differential supports trade direction.

        Positive rate differential (fed > ecb) favours USD strength:
          - LONG on USD-denominated pair -> aligns with positive diff
          - SHORT on USD-denominated pair -> aligns with negative diff
        If rate_differential is unavailable we allow the trade through.
        """
        if rate_differential is None:
            return True
        if direction == SignalDirection.LONG and rate_differential > Decimal("0"):
            return True
        return bool(direction == SignalDirection.SHORT and rate_differential < Decimal("0"))

    @staticmethod
    def _cot_filter(cot_pct: Decimal | None) -> bool:
        """Reject signal if COT positioning is in extreme territory.

        Top/bottom 10 percentile indicates crowd is heavily positioned
        in the breakout direction, raising contrarian risk.
        """
        if cot_pct is None:
            return True  # no data -> allow
        return not (cot_pct < _COT_CONTRARIAN_LOW or cot_pct > _COT_CONTRARIAN_HIGH)

    # ------------------------------------------------------------------
    # Scoring helpers (0-1 scale)
    # ------------------------------------------------------------------

    @staticmethod
    def _score_technical(adx: Decimal, threshold: Decimal) -> Decimal:
        """Score technical strength based on how far ADX exceeds threshold.

        ADX at threshold -> 0.5, capped at 1.0 when ADX >= 50.
        """
        if adx <= threshold:
            return Decimal("0")
        max_adx = Decimal("50")
        score = Decimal("0.5") + (adx - threshold) / (max_adx - threshold) * Decimal("0.5")
        return min(score, Decimal("1"))

    @staticmethod
    def _score_macro(
        rate_differential: Decimal | None,
        direction: SignalDirection,
    ) -> Decimal:
        """Score macro alignment from rate differential magnitude.

        Larger absolute differential in the favourable direction -> higher score.
        """
        if rate_differential is None:
            return Decimal("0.5")  # neutral when missing
        abs_diff = abs(rate_differential)
        # Normalize: 0 diff -> 0.5, 3%+ diff -> 1.0
        raw = Decimal("0.5") + abs_diff / Decimal("6")
        return min(raw, Decimal("1"))

    @staticmethod
    def _score_sentiment(
        cot_pct: Decimal | None,
        direction: SignalDirection,
    ) -> Decimal:
        """Score sentiment from COT net speculative percentile.

        For LONG: higher percentile is mildly supportive (crowd on side).
        For SHORT: lower percentile is supportive.
        Extremes are already filtered by the COT gate.
        """
        if cot_pct is None:
            return Decimal("0.5")
        normalised = cot_pct / Decimal("100")
        if direction == SignalDirection.LONG:
            return normalised
        return Decimal("1") - normalised

    @staticmethod
    def _score_cross_asset(snapshot: DataSnapshot) -> Decimal:
        """Score cross-asset confirmation.

        Uses DXY direction, bond spread, and VRP z-score.
        """
        score = Decimal("0.5")  # baseline
        ca = snapshot.cross_asset

        # DXY: strong dollar favours LONG USD pairs
        if ca.dxy is not None:
            if ca.dxy > Decimal("100"):
                score += Decimal("0.1")
            elif ca.dxy < Decimal("95"):
                score -= Decimal("0.1")

        # VRP z-score: positive -> volatility premium is high (risk-off)
        if ca.vrp_zscore is not None:
            if ca.vrp_zscore > Decimal("1"):
                score -= Decimal("0.1")
            elif ca.vrp_zscore < Decimal("-1"):
                score += Decimal("0.1")

        return max(Decimal("0"), min(score, Decimal("1")))
