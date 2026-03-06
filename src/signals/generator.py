"""Signal generation orchestrator - coordinates the full pipeline (T044).

Implements the 6-stage signal generation pipeline defined in signal_engine.md:

1. Regime Detection (already in DataSnapshot)
2. Strategy Selection (based on regime)
3. Signal Generation (each selected strategy produces candidates)
4. Meta-Labeling Filter (P(profit) > 0.50)
5. LLM Confidence Modulation (+/-15% max)
6. 6-Layer Position Sizing
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Protocol, runtime_checkable
from uuid import uuid4

import structlog

from src.interfaces.signals import (
    ComponentScores,
    RegimeState,
    Signal,
    SignalDirection,
    SignalStatus,
)

if TYPE_CHECKING:
    from src.config.settings import RiskConfig
    from src.interfaces.data import DataSnapshot
    from src.interfaces.llm import ConfidenceModulator
    from src.interfaces.risk import PortfolioSnapshot, PositionSizer, PositionSizeResult
    from src.interfaces.strategies import CandidateSignal, Strategy

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Internal protocol: PortfolioManager
# ---------------------------------------------------------------------------
# The PortfolioManager protocol is defined here because there is no
# existing interface for it in the codebase yet.  It wraps the read-side
# queries the generator needs: trade eligibility checks and portfolio state.
# ---------------------------------------------------------------------------


@runtime_checkable
class PortfolioManager(Protocol):
    """Read-side portfolio queries used by the signal generator."""

    def can_open_trade(self, strategy_id: str) -> tuple[bool, str]:
        """Return (allowed, reason) for opening a new trade."""
        ...

    def get_snapshot(self) -> PortfolioSnapshot:
        """Return the current portfolio state."""
        ...


# ---------------------------------------------------------------------------
# Internal protocol: MetaLabeler
# ---------------------------------------------------------------------------


@runtime_checkable
class MetaLabeler(Protocol):
    """Predicts the probability of a candidate signal being profitable."""

    def predict_probability(
        self, candidate: CandidateSignal, snapshot: DataSnapshot
    ) -> Decimal:
        """Return P(profit) in [0, 1]."""
        ...


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_META_LABEL_THRESHOLD = Decimal("0.50")
_DEFAULT_META_SCORE = Decimal("0.60")
_MAX_LLM_MODULATION = Decimal("0.15")
_MIN_LLM_MODULATION = Decimal("-0.15")
_ZERO = Decimal("0")
_ONE = Decimal("1")
_SIGNAL_EXPIRY_HOURS = 4


# ---------------------------------------------------------------------------
# Signal Generator
# ---------------------------------------------------------------------------


class SignalGenerator:
    """Orchestrates the signal generation pipeline.

    Pipeline stages (strict order per signal_engine.md contract):
    1. Regime Detection (already in DataSnapshot)
    2. Strategy Selection (based on regime)
    3. Signal Generation (each selected strategy produces candidates)
    4. Meta-Labeling Filter (P(profit) > 0.50)
    5. LLM Confidence Modulation (+/-15% max)
    6. 6-Layer Position Sizing
    """

    def __init__(
        self,
        strategies: list[Strategy],
        position_sizer: PositionSizer,
        portfolio_manager: PortfolioManager,
        meta_labeler: MetaLabeler | None = None,
        confidence_modulator: ConfidenceModulator | None = None,
        risk_config: RiskConfig | None = None,
        trust_weights: dict | None = None,
    ) -> None:
        self.strategies = strategies
        self.position_sizer = position_sizer
        self.portfolio = portfolio_manager
        self.meta_labeler = meta_labeler
        self.confidence_modulator = confidence_modulator
        self._risk_config = risk_config
        self._trust_weights = trust_weights or {
            "technical": 0.25,
            "macro": 0.35,
            "cross_asset": 0.20,
            "sentiment": 0.20,
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(self, snapshot: DataSnapshot) -> list[Signal]:
        """Run the full signal generation pipeline.

        Returns a list of fully-scored Signal objects ready for
        approval/execution.  Strategies that produce no candidate,
        fail the meta-label threshold, or are sized to zero units
        are silently filtered.
        """
        signals: list[Signal] = []

        # Stage 2: Strategy selection based on regime
        active_strategies = self._select_strategies(snapshot.regime)
        logger.info(
            "strategies_selected",
            regime=snapshot.regime.regime.value,
            count=len(active_strategies),
            names=[s.get_name() for s in active_strategies],
        )

        if not active_strategies:
            logger.info(
                "no_active_strategies",
                regime=snapshot.regime.regime.value,
            )
            return signals

        # Stage 3-6: Process each strategy through the pipeline
        for strategy in active_strategies:
            try:
                signal = self._process_strategy(strategy, snapshot)
                if signal is not None:
                    signals.append(signal)
            except Exception:
                logger.exception(
                    "strategy_pipeline_error",
                    strategy=strategy.get_name(),
                )

        logger.info(
            "pipeline_complete",
            total_signals=len(signals),
            regime=snapshot.regime.regime.value,
        )
        return signals

    # ------------------------------------------------------------------
    # Pipeline stages
    # ------------------------------------------------------------------

    def _process_strategy(
        self, strategy: Strategy, snapshot: DataSnapshot
    ) -> Signal | None:
        """Run a single strategy through pipeline stages 3-6."""
        # Stage 3: Signal generation
        candidate = strategy.generate_signal(snapshot)
        if candidate is None:
            return None

        # Check if strategy already has an open trade
        can_trade, reason = self.portfolio.can_open_trade(candidate.strategy_id)
        if not can_trade:
            logger.info(
                "trade_blocked",
                strategy=candidate.strategy_id,
                reason=reason,
            )
            return None

        # Stage 4: Meta-Labeling Filter
        meta_score = self._apply_meta_label(candidate, snapshot)
        if meta_score is None:
            return None

        # Stage 5: LLM Confidence Modulation
        final_confidence, llm_mod = self._apply_confidence_modulation(
            candidate, snapshot
        )

        # Stage 6: Position Sizing
        size_result = self._apply_position_sizing(candidate, snapshot)
        if size_result is None or size_result.units == 0:
            logger.info("position_zero", strategy=candidate.strategy_id)
            return None

        # Build final Signal
        return self._build_signal(
            candidate=candidate,
            snapshot=snapshot,
            meta_score=meta_score,
            llm_mod=llm_mod,
            final_confidence=final_confidence,
            size_result=size_result,
        )

    def _select_strategies(self, regime: RegimeState) -> list[Strategy]:
        """Select strategies whose regime filter matches current regime."""
        return [
            s
            for s in self.strategies
            if regime.regime in s.get_regime_filter()
        ]

    def _apply_meta_label(
        self, candidate: CandidateSignal, snapshot: DataSnapshot
    ) -> Decimal | None:
        """Stage 4: Meta-Labeling filter.

        Returns the meta-label probability if the candidate passes the
        threshold, or None if filtered out.  When no meta-labeler is
        configured, a default score of 0.60 is returned.
        """
        if self.meta_labeler is not None:
            try:
                meta_prob = self.meta_labeler.predict_probability(
                    candidate, snapshot
                )
            except Exception:
                logger.exception(
                    "meta_label_error",
                    strategy=candidate.strategy_id,
                )
                return None

            if meta_prob < _META_LABEL_THRESHOLD:
                logger.info(
                    "meta_label_filtered",
                    strategy=candidate.strategy_id,
                    probability=float(meta_prob),
                )
                return None
            return meta_prob

        return _DEFAULT_META_SCORE

    def _apply_confidence_modulation(
        self, candidate: CandidateSignal, snapshot: DataSnapshot
    ) -> tuple[Decimal, Decimal]:
        """Stage 5: LLM Confidence Modulation.

        Returns (final_confidence, llm_modulation_delta).  The delta is
        clamped to +/-15% as per the contract.
        """
        base_confidence = candidate.strength

        if self.confidence_modulator is not None:
            try:
                llm_adjusted = self.confidence_modulator.modulate(
                    base_confidence,
                    candidate.direction,
                    {"snapshot": snapshot},
                )
                # Compute the raw delta and clamp to +/-15%
                raw_delta = llm_adjusted - base_confidence
                llm_mod = max(
                    _MIN_LLM_MODULATION,
                    min(_MAX_LLM_MODULATION, raw_delta),
                )
                final_confidence = base_confidence + llm_mod
                # Ensure confidence stays in [0, 1]
                final_confidence = max(_ZERO, min(_ONE, final_confidence))
            except Exception:
                logger.exception(
                    "confidence_modulation_error",
                    strategy=candidate.strategy_id,
                )
                llm_mod = _ZERO
                final_confidence = base_confidence
        else:
            llm_mod = _ZERO
            final_confidence = base_confidence

        return final_confidence, llm_mod

    def _apply_position_sizing(
        self, candidate: CandidateSignal, snapshot: DataSnapshot
    ) -> PositionSizeResult | None:
        """Stage 6: 6-Layer Position Sizing.

        Returns the sizing result or None on error.
        """
        try:
            portfolio_state = self.portfolio.get_snapshot()

            # Compute recent returns from H4 bars for EWMA vol
            recent_returns: list[float] = []
            bars = snapshot.ohlcv_h4
            if len(bars) >= 2:
                for j in range(1, len(bars)):
                    prev_close = float(bars[j - 1].close)
                    cur_close = float(bars[j].close)
                    if prev_close > 0:
                        recent_returns.append(cur_close / prev_close - 1.0)

            # Extract carry data from macro context
            carry_data = None
            macro = snapshot.macro
            if macro.fed_funds_rate is not None and macro.ecb_deposit_rate is not None:
                carry_data = {
                    "fed_rate": float(macro.fed_funds_rate),
                    "ecb_rate": float(macro.ecb_deposit_rate),
                    "direction": candidate.direction.value,
                }

            # Extract cross-asset data for VRP adjustment
            cross_asset_data = None
            if snapshot.cross_asset.vrp_zscore is not None:
                cross_asset_data = {
                    "vrp_zscore": float(snapshot.cross_asset.vrp_zscore),
                }

            return self.position_sizer.calculate(
                candidate, portfolio_state, self._risk_config,
                recent_returns=recent_returns,
                carry_data=carry_data,
                cross_asset_data=cross_asset_data,
            )
        except Exception:
            logger.exception(
                "position_sizing_error",
                strategy=candidate.strategy_id,
            )
            return None

    # ------------------------------------------------------------------
    # Signal construction helpers
    # ------------------------------------------------------------------

    def _build_signal(
        self,
        candidate: CandidateSignal,
        snapshot: DataSnapshot,
        meta_score: Decimal,
        llm_mod: Decimal,
        final_confidence: Decimal,
        size_result: PositionSizeResult,
    ) -> Signal:
        """Assemble a fully-scored Signal from pipeline outputs."""
        rr_ratio = self._calculate_rr(candidate)
        ev = self._calculate_ev(final_confidence, rr_ratio)

        now = datetime.now(UTC)

        # Apply trust weights to component scores
        # Multiply by 4 to normalize (4 weights sum to ~1.0, so w*4 = neutral at 0.25)
        tw = self._trust_weights
        weighted_scores = ComponentScores(
            technical=candidate.component_scores.technical * Decimal(str(tw["technical"])) * 4,
            macro=candidate.component_scores.macro * Decimal(str(tw["macro"])) * 4,
            sentiment=candidate.component_scores.sentiment * Decimal(str(tw["sentiment"])) * 4,
            cross_asset=candidate.component_scores.cross_asset * Decimal(str(tw["cross_asset"])) * 4,
            meta_label=meta_score,
            llm_modulation=llm_mod,
        )

        signal = Signal(
            id=uuid4(),
            timestamp=now,
            direction=candidate.direction,
            entry_price=candidate.entry_price,
            stop_loss=candidate.stop_loss,
            take_profit=candidate.take_profit,
            position_size_units=size_result.units,
            position_size_pct=size_result.pct_of_capital,
            confidence=final_confidence,
            regime=snapshot.regime.regime.value,
            status=SignalStatus.GENERATED,
            component_scores=weighted_scores,
            strategy_id=candidate.strategy_id,
            timeframe=candidate.timeframe,
            risk_reward_ratio=rr_ratio,
            expected_value=ev,
            expiry=self._calculate_expiry(now),
        )

        logger.info(
            "signal_generated",
            signal_id=str(signal.id),
            strategy=signal.strategy_id,
            direction=signal.direction.value,
            confidence=float(signal.confidence),
            rr_ratio=float(signal.risk_reward_ratio),
            ev=float(signal.expected_value),
            units=signal.position_size_units,
        )

        return signal

    # ------------------------------------------------------------------
    # Calculation helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _calculate_rr(candidate: CandidateSignal) -> Decimal:
        """Calculate risk:reward ratio.

        LONG  -> risk = entry - stop_loss, reward = take_profit - entry
        SHORT -> risk = stop_loss - entry, reward = entry - take_profit
        """
        if candidate.direction == SignalDirection.LONG:
            risk = candidate.entry_price - candidate.stop_loss
            reward = candidate.take_profit - candidate.entry_price
        else:
            risk = candidate.stop_loss - candidate.entry_price
            reward = candidate.entry_price - candidate.take_profit

        if risk <= _ZERO:
            return _ZERO

        try:
            return reward / risk
        except (InvalidOperation, ZeroDivisionError):
            return _ZERO

    @staticmethod
    def _calculate_ev(confidence: Decimal, rr_ratio: Decimal) -> Decimal:
        """Calculate expected value.

        EV = P(win) * RR - P(loss)
           = confidence * rr_ratio - (1 - confidence)
        """
        try:
            return confidence * rr_ratio - (_ONE - confidence)
        except (InvalidOperation, ArithmeticError):
            return _ZERO

    @staticmethod
    def _calculate_expiry(timestamp: datetime) -> datetime:
        """Signal expires at the next 4H candle close.

        Adds ``_SIGNAL_EXPIRY_HOURS`` hours to the snapshot timestamp.
        """
        return timestamp + timedelta(hours=_SIGNAL_EXPIRY_HOURS)
