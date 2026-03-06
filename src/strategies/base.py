"""Base strategy class implementing common entry/exit logic (T040).

All concrete strategies inherit from BaseStrategy, which handles
regime filtering, minimum R:R gating, and price-level calculations.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import TYPE_CHECKING

import structlog

from src.interfaces.signals import SignalDirection

if TYPE_CHECKING:
    from src.interfaces.data import DataSnapshot
    from src.interfaces.strategies import CandidateSignal

log = structlog.get_logger(__name__)


class BaseStrategy(ABC):
    """Base strategy with common entry/exit logic.

    Subclasses implement ``evaluate`` with strategy-specific rules.
    ``generate_signal`` orchestrates regime filtering and R:R checks
    so that individual strategies only need to focus on their own
    entry/exit conditions.
    """

    # ------------------------------------------------------------------
    # Abstract interface -- every strategy must implement these
    # ------------------------------------------------------------------

    @abstractmethod
    def get_name(self) -> str:
        """Return a unique human-readable strategy identifier."""
        ...

    @abstractmethod
    def get_regime_filter(self) -> list:
        """Return the list of RegimeType values this strategy trades in."""
        ...

    @abstractmethod
    def get_min_rr(self) -> Decimal:
        """Return the minimum acceptable risk/reward ratio."""
        ...

    @abstractmethod
    def evaluate(self, snapshot: DataSnapshot) -> CandidateSignal | None:
        """Evaluate strategy-specific entry conditions.

        Returns a CandidateSignal if all conditions are met, else None.
        """
        ...

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def generate_signal(self, snapshot: DataSnapshot) -> CandidateSignal | None:
        """Generate a signal if regime matches and conditions are met.

        Steps:
        1. Check that the current regime is in the strategy's filter list.
        2. Delegate to ``evaluate`` for strategy-specific conditions.
        3. Validate that the candidate meets the minimum R:R threshold.
        """
        # Step 1 -- regime filter
        if snapshot.regime.regime not in self.get_regime_filter():
            log.debug(
                "regime_filtered",
                strategy=self.get_name(),
                regime=snapshot.regime.regime.value,
            )
            return None

        # Step 2 -- strategy-specific evaluation
        candidate = self.evaluate(snapshot)
        if candidate is None:
            return None

        # Step 3 -- minimum R:R gate
        if (
            candidate.entry_price
            and candidate.stop_loss
            and candidate.take_profit
        ):
            rr = self._calculate_rr(candidate)
            if rr < self.get_min_rr():
                log.info(
                    "rr_below_minimum",
                    strategy=self.get_name(),
                    calculated_rr=str(rr),
                    min_rr=str(self.get_min_rr()),
                )
                return None

        log.info(
            "signal_generated",
            strategy=self.get_name(),
            direction=candidate.direction.value,
            entry=str(candidate.entry_price),
        )
        return candidate

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _calculate_rr(self, signal: CandidateSignal) -> Decimal:
        """Calculate the risk/reward ratio for a candidate signal.

        R:R = |take_profit - entry| / |entry - stop_loss|
        """
        risk = abs(signal.entry_price - signal.stop_loss)
        if risk == Decimal("0"):
            return Decimal("0")
        reward = abs(signal.take_profit - signal.entry_price)
        return reward / risk

    def _calculate_stop_loss(
        self,
        entry: Decimal,
        direction: SignalDirection,
        atr: Decimal,
        multiplier: float,
    ) -> Decimal:
        """Compute stop-loss price based on ATR and direction.

        LONG  -> SL below entry
        SHORT -> SL above entry
        """
        offset = atr * Decimal(str(multiplier))
        if direction == SignalDirection.LONG:
            return entry - offset
        return entry + offset

    def _calculate_take_profit(
        self,
        entry: Decimal,
        direction: SignalDirection,
        atr: Decimal,
        multiplier: float,
    ) -> Decimal:
        """Compute take-profit price based on ATR and direction.

        LONG  -> TP above entry
        SHORT -> TP below entry
        """
        offset = atr * Decimal(str(multiplier))
        if direction == SignalDirection.LONG:
            return entry + offset
        return entry - offset
