"""Strategy protocol interfaces (T015).

Defines the contract every trading strategy must implement, plus the
intermediate CandidateSignal produced before risk sizing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from decimal import Decimal

    from src.interfaces.data import DataSnapshot
    from src.interfaces.signals import ComponentScores, RegimeType, SignalDirection


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class CandidateSignal:
    """Pre-sized signal candidate produced by a strategy."""

    direction: SignalDirection
    entry_price: Decimal
    stop_loss: Decimal
    take_profit: Decimal
    strength: Decimal
    component_scores: ComponentScores
    strategy_id: str
    timeframe: str


# ---------------------------------------------------------------------------
# Protocol interfaces
# ---------------------------------------------------------------------------


@runtime_checkable
class Strategy(Protocol):
    """Contract that every trading strategy must satisfy."""

    def generate_signal(self, snapshot: DataSnapshot) -> CandidateSignal | None: ...

    def get_name(self) -> str: ...

    def get_regime_filter(self) -> list[RegimeType]: ...

    def get_min_rr(self) -> Decimal: ...
