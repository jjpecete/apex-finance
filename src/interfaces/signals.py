"""Signal generation protocol interfaces (T014).

Defines regime detection, signal lifecycle, and the composite Signal
dataclass that flows through the approval and execution pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime
    from decimal import Decimal
    from uuid import UUID

    from src.interfaces.data import DataSnapshot, OHLCVBar


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class RegimeType(Enum):
    """Market regime classification."""

    TRENDING = "trending"
    RANGING = "ranging"
    VOLATILE = "volatile"
    UNCERTAIN = "uncertain"


class SignalDirection(Enum):
    """Trade direction."""

    LONG = "long"
    SHORT = "short"


class SignalStatus(Enum):
    """Lifecycle status of a generated signal."""

    GENERATED = "generated"
    PRESENTED = "presented"
    APPROVED = "approved"
    REJECTED = "rejected"
    MODIFIED = "modified"
    EXECUTED = "executed"
    EXPIRED = "expired"


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class RegimeState:
    """Output of a regime detector -- describes current market regime."""

    regime: RegimeType
    confidence: Decimal
    adx_value: Decimal | None = None
    detectors_agree: bool = False


@dataclass
class ComponentScores:
    """Breakdown of signal confidence by contributing component."""

    technical: Decimal
    macro: Decimal
    sentiment: Decimal
    cross_asset: Decimal
    meta_label: Decimal
    llm_modulation: Decimal


@dataclass
class Signal:
    """A fully scored trade signal ready for approval/execution."""

    id: UUID
    timestamp: datetime
    direction: SignalDirection
    entry_price: Decimal
    stop_loss: Decimal
    take_profit: Decimal
    position_size_units: int
    position_size_pct: Decimal
    confidence: Decimal
    regime: str
    status: SignalStatus
    component_scores: ComponentScores
    strategy_id: str
    timeframe: str
    risk_reward_ratio: Decimal
    expected_value: Decimal
    expiry: datetime


# ---------------------------------------------------------------------------
# Protocol interfaces
# ---------------------------------------------------------------------------


@runtime_checkable
class RegimeDetector(Protocol):
    """Contract for detecting the current market regime."""

    def detect(
        self, bars_h4: list[OHLCVBar], bars_d: list[OHLCVBar]
    ) -> RegimeState: ...


@runtime_checkable
class SignalGenerator(Protocol):
    """Contract for producing trade signals from a market snapshot."""

    def generate(self, snapshot: DataSnapshot) -> list[Signal]: ...
