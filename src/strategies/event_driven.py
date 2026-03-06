"""Strategy C -- Event-Driven: Economic surprise + CB communication (T043).

Entry conditions:
  1. Any regime (regime_filter = ALL)
  2. |surprise| > tier threshold
     - Tier 1 (FOMC/NFP/ECB): 0.75 SD
     - Tier 2 (CPI/PMI/Retail Sales): 1.0 SD
  3. Within 5 min to 3 h window after event
  4. Direction based on surprise sign and event type
  5. Asymmetric sizing: +20% for negative surprises

Exit rules:
  - SL: 1.5x ATR(1H)
  - TP: 3x ATR(1H) or session close
  - Time stop: 3 hours
  - Regime override: tighten SL to 1x ATR if regime is VOLATILE

Min R:R = 1:2 | Vol target = 3%
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING

import structlog

from src.config.settings import StrategyCConfig
from src.interfaces.signals import ComponentScores, RegimeType, SignalDirection
from src.interfaces.strategies import CandidateSignal
from src.strategies.base import BaseStrategy

if TYPE_CHECKING:
    from src.interfaces.data import DataSnapshot

log = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Event classification
# ---------------------------------------------------------------------------


class EventTier(Enum):
    """Classification of economic events by market-moving potential."""

    TIER_1 = "tier_1"  # FOMC, NFP, ECB -- threshold 0.75 SD
    TIER_2 = "tier_2"  # CPI, PMI, Retail Sales -- threshold 1.0 SD


# Canonical event names mapped to their tier
_TIER_1_EVENTS: frozenset[str] = frozenset({
    "FOMC",
    "NFP",
    "ECB",
    "FED_RATE_DECISION",
    "ECB_RATE_DECISION",
    "NONFARM_PAYROLLS",
})

_TIER_2_EVENTS: frozenset[str] = frozenset({
    "CPI",
    "PMI",
    "RETAIL_SALES",
    "US_CPI",
    "EU_CPI",
    "US_PMI",
    "EU_PMI",
    "ISM_PMI",
})


@dataclass
class EconomicEvent:
    """Represents a released economic data point with its surprise value.

    Attributes:
        name: Canonical event identifier (e.g. "FOMC", "CPI").
        release_time: UTC timestamp of the data release.
        actual: Reported value.
        forecast: Consensus forecast prior to release.
        surprise_sd: Surprise magnitude in standard deviations.
        historical_mean: Historical average for this event (for similarity).
        historical_sd: Standard deviation of historical surprises.
    """

    name: str
    release_time: datetime
    actual: Decimal
    forecast: Decimal
    surprise_sd: Decimal
    historical_mean: Decimal = Decimal("0")
    historical_sd: Decimal = Decimal("1")


class EventDrivenStrategy(BaseStrategy):
    """Economic-surprise event-driven strategy."""

    def __init__(self, config: StrategyCConfig | None = None) -> None:
        self._cfg = config or StrategyCConfig()
        self._pending_event: EconomicEvent | None = None

    # ------------------------------------------------------------------
    # BaseStrategy interface
    # ------------------------------------------------------------------

    def get_name(self) -> str:
        return "event_driven"

    def get_regime_filter(self) -> list[RegimeType]:
        """Event-driven trades in all regime types."""
        return [
            RegimeType.TRENDING,
            RegimeType.RANGING,
            RegimeType.VOLATILE,
            RegimeType.UNCERTAIN,
        ]

    def get_min_rr(self) -> Decimal:
        return Decimal(str(self._cfg.min_rr))

    # ------------------------------------------------------------------
    # Event injection
    # ------------------------------------------------------------------

    def set_event(self, event: EconomicEvent) -> None:
        """Inject an economic event for evaluation on the next snapshot."""
        self._pending_event = event
        log.info(
            "event_driven.event_set",
            event_name=event.name,
            surprise_sd=str(event.surprise_sd),
            release_time=event.release_time.isoformat(),
        )

    # ------------------------------------------------------------------
    # Core evaluation
    # ------------------------------------------------------------------

    def evaluate(self, snapshot: DataSnapshot) -> CandidateSignal | None:
        """Evaluate event-driven entry conditions."""
        if self._pending_event is None:
            return None

        event = self._pending_event
        indicators = snapshot.indicators

        # -- Pre-flight: required indicators --------------------------------
        if indicators.atr_14 is None:
            log.debug("event_driven.missing_atr")
            return None

        # -- Condition 1: Classify event tier ------------------------------
        tier = self._classify_event(event.name)
        if tier is None:
            log.debug("event_driven.unknown_event", event_name=event.name)
            return None

        # -- Condition 2: Surprise exceeds tier threshold ------------------
        threshold = self._get_threshold(tier)
        if abs(event.surprise_sd) < threshold:
            log.debug(
                "event_driven.surprise_below_threshold",
                surprise_sd=str(event.surprise_sd),
                threshold=str(threshold),
                tier=tier.value,
            )
            return None

        # -- Condition 3: Within valid time window -------------------------
        if not self._within_window(event.release_time, snapshot.timestamp):
            log.debug(
                "event_driven.outside_window",
                release=event.release_time.isoformat(),
                now=snapshot.timestamp.isoformat(),
            )
            return None

        # -- Condition 4: Direction from surprise sign + event type --------
        direction = self._determine_direction(event)

        # -- Build candidate -----------------------------------------------
        current_close = snapshot.ohlcv_h1[-1].close
        entry_price = current_close

        # Use 1H ATR for event-driven (more responsive timeframe)
        atr_1h = indicators.atr_14

        # SL / TP based on ATR(1H)
        sl_multiplier = self._cfg.sl_atr_multiplier
        tp_multiplier = self._cfg.tp_atr_multiplier

        # Regime override: tighten SL in volatile regime
        if snapshot.regime.regime == RegimeType.VOLATILE:
            sl_multiplier = 1.0
            log.info("event_driven.volatile_regime_sl_tightened")

        stop_loss = self._calculate_stop_loss(
            entry_price, direction, atr_1h, sl_multiplier
        )
        take_profit = self._calculate_take_profit(
            entry_price, direction, atr_1h, tp_multiplier
        )

        # -- Condition 5: Asymmetric sizing for negative surprises ---------
        is_negative_surprise = event.surprise_sd < Decimal("0")
        sizing_boost = (
            Decimal(str(self._cfg.negative_surprise_boost))
            if is_negative_surprise
            else Decimal("1")
        )

        # Component scores
        technical_score = self._score_technical(atr_1h, snapshot)
        macro_score = self._score_macro(event)
        sentiment_score = self._score_sentiment(event, snapshot)
        cross_asset_score = self._score_cross_asset(snapshot)

        component_scores = ComponentScores(
            technical=technical_score,
            macro=macro_score,
            sentiment=sentiment_score,
            cross_asset=cross_asset_score,
            meta_label=Decimal("0"),
            llm_modulation=Decimal("0"),
        )

        # Strength incorporates surprise magnitude and sizing boost
        surprise_strength = min(
            abs(event.surprise_sd) / Decimal("3"), Decimal("1")
        )
        strength = surprise_strength * sizing_boost
        strength = min(strength, Decimal("1"))

        log.info(
            "event_driven.candidate",
            event_name=event.name,
            direction=direction.value,
            surprise_sd=str(event.surprise_sd),
            sizing_boost=str(sizing_boost),
            entry=str(entry_price),
            sl=str(stop_loss),
            tp=str(take_profit),
        )

        # Clear the pending event after evaluation
        self._pending_event = None

        return CandidateSignal(
            direction=direction,
            entry_price=entry_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            strength=strength,
            component_scores=component_scores,
            strategy_id=self.get_name(),
            timeframe="H1",
        )

    # ------------------------------------------------------------------
    # Condition helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _classify_event(event_name: str) -> EventTier | None:
        """Map an event name to its tier, or None if unrecognised."""
        canonical = event_name.upper().replace(" ", "_")
        if canonical in _TIER_1_EVENTS:
            return EventTier.TIER_1
        if canonical in _TIER_2_EVENTS:
            return EventTier.TIER_2
        return None

    def _get_threshold(self, tier: EventTier) -> Decimal:
        """Return the surprise SD threshold for the given tier."""
        if tier == EventTier.TIER_1:
            return Decimal(str(self._cfg.tier1_threshold))
        return Decimal(str(self._cfg.tier2_threshold))

    def _within_window(
        self, release_time: datetime, current_time: datetime
    ) -> bool:
        """Check that current_time is within [5min, 3h] after release_time."""
        elapsed = current_time - release_time
        min_window = timedelta(minutes=self._cfg.window_min_minutes)
        max_window = timedelta(hours=self._cfg.window_max_hours)
        return min_window <= elapsed <= max_window

    @staticmethod
    def _determine_direction(event: EconomicEvent) -> SignalDirection:
        """Derive trade direction from surprise sign and event type.

        Positive surprise on US data (NFP, CPI, PMI) -> USD strength -> LONG
        Negative surprise on US data -> USD weakness -> SHORT
        For ECB/EU data: opposite interpretation (EUR strength/weakness).
        """
        canonical = event.name.upper().replace(" ", "_")
        is_eu_event = canonical in {"ECB", "ECB_RATE_DECISION", "EU_CPI", "EU_PMI"}

        if is_eu_event:
            # Positive EU surprise -> EUR strength -> SHORT on USD pair
            return (
                SignalDirection.SHORT
                if event.surprise_sd > Decimal("0")
                else SignalDirection.LONG
            )
        # US / global event: positive surprise -> USD strength -> LONG
        return (
            SignalDirection.LONG
            if event.surprise_sd > Decimal("0")
            else SignalDirection.SHORT
        )

    # ------------------------------------------------------------------
    # Scoring helpers (0-1 scale)
    # ------------------------------------------------------------------

    @staticmethod
    def _score_technical(atr: Decimal, snapshot: DataSnapshot) -> Decimal:
        """Score technical context based on volatility expansion.

        Higher ATR relative to recent history indicates strong event impact.
        """
        # Simple normalisation against a baseline ATR
        if atr == Decimal("0"):
            return Decimal("0.5")
        # Score rises with ATR expansion; baseline at 0.5
        return min(Decimal("0.8"), Decimal("0.5") + atr * Decimal("10"))

    @staticmethod
    def _score_macro(event: EconomicEvent) -> Decimal:
        """Score macro from event surprise magnitude.

        Larger surprises -> higher macro relevance.
        """
        raw = abs(event.surprise_sd) / Decimal("3")
        return min(raw, Decimal("1"))

    @staticmethod
    def _score_sentiment(event: EconomicEvent, snapshot: DataSnapshot) -> Decimal:
        """Score sentiment: how much the surprise contrasts with positioning.

        If COT positioning opposed surprise direction -> stronger signal.
        """
        sentiment = snapshot.sentiment
        if sentiment.cot_net_spec_pct_52w is None:
            return Decimal("0.5")

        pct = sentiment.cot_net_spec_pct_52w
        # Surprise positive but crowd is short (low percentile) -> contrarian boost
        if event.surprise_sd > Decimal("0") and pct < Decimal("30"):
            return Decimal("0.8")
        if event.surprise_sd < Decimal("0") and pct > Decimal("70"):
            return Decimal("0.8")
        return Decimal("0.5")

    @staticmethod
    def _score_cross_asset(snapshot: DataSnapshot) -> Decimal:
        """Score cross-asset confirmation for event impact."""
        ca = snapshot.cross_asset
        score = Decimal("0.5")
        # EM stress flag -> risk-off amplification
        if ca.em_stress_flag:
            score += Decimal("0.15")
        # High VRP z-score during event -> amplified reaction
        if ca.vrp_zscore is not None and ca.vrp_zscore > Decimal("1"):
            score += Decimal("0.1")
        return min(score, Decimal("1"))

    # ------------------------------------------------------------------
    # Regime-override helpers (called by execution layer)
    # ------------------------------------------------------------------

    def get_volatile_sl_multiplier(self) -> float:
        """Return the tightened SL multiplier for volatile regime.

        When regime is VOLATILE during an open event-driven trade,
        SL should be tightened from 1.5x ATR to 1x ATR.
        """
        return 1.0

    def get_time_stop_hours(self) -> int:
        """Return the maximum holding period in hours."""
        return self._cfg.time_stop_hours
