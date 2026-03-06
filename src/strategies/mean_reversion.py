"""Strategy B -- Mean-Reversion: BB touch + RSI extreme + Stochastic (T042).

Entry conditions (ALL must be true):
  1. Regime = RANGING (ADX < 20)
  2. Price touches/crosses Bollinger Band (lower -> LONG, upper -> SHORT)
  3. RSI < 30 for LONG  |  RSI > 70 for SHORT
  4. Stochastic %K < 20 for LONG  |  %K > 80 for SHORT
  5. Macro direction filter (not strongly opposing)

Exit rules:
  - SL: 1x ATR(4H) from entry
  - TP: Bollinger Band middle (SMA20)
  - Time stop: 2 days
  - Regime-change stop: close immediately if regime transitions to
    TRENDING or VOLATILE

Min R:R = 1:1.5 | Vol target = 3%
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

import structlog

from src.config.settings import StrategyBConfig
from src.interfaces.signals import ComponentScores, RegimeType, SignalDirection
from src.interfaces.strategies import CandidateSignal
from src.strategies.base import BaseStrategy

if TYPE_CHECKING:
    from src.interfaces.data import DataSnapshot

log = structlog.get_logger(__name__)


class MeanReversionStrategy(BaseStrategy):
    """Bollinger Band + RSI + Stochastic mean-reversion strategy."""

    def __init__(self, config: StrategyBConfig | None = None) -> None:
        self._cfg = config or StrategyBConfig()

    # ------------------------------------------------------------------
    # BaseStrategy interface
    # ------------------------------------------------------------------

    def get_name(self) -> str:
        return "mean_reversion"

    def get_regime_filter(self) -> list[RegimeType]:
        return [RegimeType.RANGING]

    def get_min_rr(self) -> Decimal:
        return Decimal(str(self._cfg.min_rr))

    # ------------------------------------------------------------------
    # Core evaluation
    # ------------------------------------------------------------------

    def evaluate(self, snapshot: DataSnapshot) -> CandidateSignal | None:
        """Check all five entry conditions and build a CandidateSignal."""
        indicators = snapshot.indicators
        macro = snapshot.macro

        # -- Pre-flight: required indicators must be present ---------------
        required = [
            indicators.bb_upper,
            indicators.bb_lower,
            indicators.bb_middle,
            indicators.rsi_14,
            indicators.stoch_k,
            indicators.atr_14,
        ]
        if any(v is None for v in required):
            log.debug("mean_reversion.missing_indicators")
            return None

        # -- Condition 1: ADX confirms ranging (checked via regime filter,
        #    but we double-check with the ADX value for safety) ------------
        if indicators.adx_14 is not None:
            adx_ranging_ceiling = Decimal("20")
            if indicators.adx_14 > adx_ranging_ceiling:
                log.debug(
                    "mean_reversion.adx_too_high",
                    adx=str(indicators.adx_14),
                )
                return None

        # -- Condition 2 & 3 & 4: Determine direction from BB, RSI, Stoch --
        current_close = snapshot.ohlcv_h4[-1].close
        direction = self._detect_direction(
            close=current_close,
            bb_upper=indicators.bb_upper,  # type: ignore[arg-type]
            bb_lower=indicators.bb_lower,  # type: ignore[arg-type]
            rsi=indicators.rsi_14,  # type: ignore[arg-type]
            stoch_k=indicators.stoch_k,  # type: ignore[arg-type]
        )
        if direction is None:
            return None

        # -- Condition 5: Macro direction filter ---------------------------
        if not self._macro_not_opposing(direction, macro.rate_differential):
            log.debug(
                "mean_reversion.macro_strongly_opposing",
                direction=direction.value,
                rate_diff=str(macro.rate_differential),
            )
            return None

        # -- Build candidate -----------------------------------------------
        entry_price = current_close
        atr = indicators.atr_14  # type: ignore[assignment]

        stop_loss = self._calculate_stop_loss(
            entry_price, direction, atr, self._cfg.sl_atr_multiplier
        )
        # TP = Bollinger Band middle (SMA20)
        take_profit = indicators.bb_middle  # type: ignore[assignment]

        # Component scores
        technical_score = self._score_technical(
            rsi=indicators.rsi_14,  # type: ignore[arg-type]
            stoch_k=indicators.stoch_k,  # type: ignore[arg-type]
            direction=direction,
        )
        macro_score = self._score_macro(macro.rate_differential, direction)
        sentiment_score = self._score_sentiment(snapshot)
        cross_asset_score = self._score_cross_asset(snapshot)

        component_scores = ComponentScores(
            technical=technical_score,
            macro=macro_score,
            sentiment=sentiment_score,
            cross_asset=cross_asset_score,
            meta_label=Decimal("0"),
            llm_modulation=Decimal("0"),
        )

        strength = (
            technical_score * Decimal("0.40")
            + macro_score * Decimal("0.25")
            + sentiment_score * Decimal("0.15")
            + cross_asset_score * Decimal("0.20")
        )

        log.info(
            "mean_reversion.candidate",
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

    def _detect_direction(
        self,
        close: Decimal,
        bb_upper: Decimal,
        bb_lower: Decimal,
        rsi: Decimal,
        stoch_k: Decimal,
    ) -> SignalDirection | None:
        """Determine direction from BB touch + RSI extreme + Stochastic.

        LONG  = price <= BB lower AND RSI < 30 AND %K < 20
        SHORT = price >= BB upper AND RSI > 70 AND %K > 80
        """
        rsi_oversold = Decimal(str(self._cfg.rsi_oversold))
        rsi_overbought = Decimal(str(self._cfg.rsi_overbought))
        stoch_low = Decimal("20")
        stoch_high = Decimal("80")

        # LONG setup
        if close <= bb_lower and rsi < rsi_oversold and stoch_k < stoch_low:
            log.debug(
                "mean_reversion.long_setup",
                close=str(close),
                bb_lower=str(bb_lower),
                rsi=str(rsi),
                stoch_k=str(stoch_k),
            )
            return SignalDirection.LONG

        # SHORT setup
        if close >= bb_upper and rsi > rsi_overbought and stoch_k > stoch_high:
            log.debug(
                "mean_reversion.short_setup",
                close=str(close),
                bb_upper=str(bb_upper),
                rsi=str(rsi),
                stoch_k=str(stoch_k),
            )
            return SignalDirection.SHORT

        return None

    @staticmethod
    def _macro_not_opposing(
        direction: SignalDirection,
        rate_differential: Decimal | None,
    ) -> bool:
        """Ensure macro is not *strongly* opposing the mean-reversion trade.

        We allow neutral or mildly opposing macro; only reject when the
        rate differential strongly favours the opposite direction.
        Threshold: |rate_diff| > 2% in the opposing direction.
        """
        if rate_differential is None:
            return True
        strong_threshold = Decimal("2")
        if direction == SignalDirection.LONG and rate_differential < -strong_threshold:
            return False
        return not (direction == SignalDirection.SHORT and rate_differential > strong_threshold)

    # ------------------------------------------------------------------
    # Regime-change stop helper (called by execution layer)
    # ------------------------------------------------------------------

    @staticmethod
    def should_exit_on_regime_change(new_regime: RegimeType) -> bool:
        """Return True if the position should be closed on regime change.

        Mean-reversion exits immediately if regime transitions to
        TRENDING or VOLATILE.
        """
        return new_regime in (RegimeType.TRENDING, RegimeType.VOLATILE)

    # ------------------------------------------------------------------
    # Scoring helpers (0-1 scale)
    # ------------------------------------------------------------------

    @staticmethod
    def _score_technical(
        rsi: Decimal,
        stoch_k: Decimal,
        direction: SignalDirection,
    ) -> Decimal:
        """Score based on how extreme RSI and Stochastic are.

        Deeper into oversold/overbought territory -> higher score.
        """
        if direction == SignalDirection.LONG:
            # RSI: 30 -> 0.5, 10 -> 1.0
            rsi_score = max(Decimal("0"), Decimal("1") - rsi / Decimal("30"))
            # Stoch: 20 -> 0.5, 0 -> 1.0
            stoch_score = max(Decimal("0"), Decimal("1") - stoch_k / Decimal("20"))
        else:
            # RSI: 70 -> 0.5, 90 -> 1.0
            rsi_score = max(Decimal("0"), (rsi - Decimal("70")) / Decimal("30"))
            rsi_score = Decimal("0.5") + rsi_score * Decimal("0.5")
            # Stoch: 80 -> 0.5, 100 -> 1.0
            stoch_score = max(Decimal("0"), (stoch_k - Decimal("80")) / Decimal("20"))
            stoch_score = Decimal("0.5") + stoch_score * Decimal("0.5")

        return (rsi_score + stoch_score) / Decimal("2")

    @staticmethod
    def _score_macro(
        rate_differential: Decimal | None,
        direction: SignalDirection,
    ) -> Decimal:
        """Score macro context for mean-reversion (neutral bias)."""
        if rate_differential is None:
            return Decimal("0.5")
        abs_diff = abs(rate_differential)
        # Small differential is better for mean-reversion
        # 0% diff -> 0.7, 3%+ diff -> 0.3
        score = Decimal("0.7") - abs_diff / Decimal("10")
        return max(Decimal("0.1"), min(score, Decimal("0.9")))

    @staticmethod
    def _score_sentiment(snapshot: DataSnapshot) -> Decimal:
        """Score sentiment from retail positioning.

        Extreme retail positioning supports mean-reversion (fade the crowd).
        """
        sentiment = snapshot.sentiment
        if sentiment.retail_long_pct is None:
            return Decimal("0.5")
        # Very high retail long % -> favours SHORT mean-reversion
        # Very high retail short % -> favours LONG mean-reversion
        deviation = abs(sentiment.retail_long_pct - Decimal("50"))
        # Normalize: 0% deviation -> 0.5, 30%+ -> 0.9
        score = Decimal("0.5") + deviation / Decimal("60")
        return min(score, Decimal("0.9"))

    @staticmethod
    def _score_cross_asset(snapshot: DataSnapshot) -> Decimal:
        """Score cross-asset for mean-reversion (low vol environment preferred)."""
        ca = snapshot.cross_asset
        score = Decimal("0.5")
        if ca.vrp_zscore is not None:
            # Low VRP z-score (calm markets) supports mean-reversion
            if ca.vrp_zscore < Decimal("0"):
                score += Decimal("0.15")
            elif ca.vrp_zscore > Decimal("1.5"):
                score -= Decimal("0.15")
        return max(Decimal("0"), min(score, Decimal("1")))
