"""Execution and trade tracking protocol interfaces (T018).

Defines contracts for order placement, fill reporting, and
open-trade lifecycle management.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime
    from decimal import Decimal
    from uuid import UUID

    from src.interfaces.signals import SignalDirection

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class ExecutionResult:
    """Result returned after an order is filled or a trade is closed."""

    trade_id: str
    fill_price: Decimal
    slippage_pips: Decimal
    timestamp: datetime


@dataclass
class TradeRecord:
    """Full record of a trade (open or closed)."""

    id: str
    signal_id: UUID
    pair: str
    direction: SignalDirection
    entry_price: Decimal
    current_price: Decimal | None
    stop_loss: Decimal
    take_profit: Decimal
    position_size: int
    unrealized_pl: Decimal | None
    status: str
    entry_time: datetime
    exit_time: datetime | None = None
    exit_reason: str | None = None
    pnl_pips: Decimal | None = None
    pnl_usd: Decimal | None = None


# ---------------------------------------------------------------------------
# Protocol interfaces
# ---------------------------------------------------------------------------


@runtime_checkable
class OrderExecutor(Protocol):
    """Contract for placing and closing orders with the broker."""

    def place_order(
        self,
        pair: str,
        units: int,
        stop_loss: Decimal,
        take_profit: Decimal,
    ) -> ExecutionResult: ...

    def close_trade(
        self,
        trade_id: str,
        units: int | None = None,
    ) -> ExecutionResult: ...


@runtime_checkable
class TradeTracker(Protocol):
    """Contract for tracking open and historical trades."""

    def get_open_trades(self) -> list[TradeRecord]: ...

    def get_trade(self, id: str) -> TradeRecord | None: ...

    def update_trade_status(self) -> None: ...
