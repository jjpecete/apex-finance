"""Risk management protocol interfaces (T016).

Defines position sizing, portfolio state tracking, and risk-limit
gate-keeping contracts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from decimal import Decimal

    from src.interfaces.signals import Signal


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class PositionSizeResult:
    """Output of the position sizer -- units and layer breakdown."""

    units: int
    pct_of_capital: Decimal
    layers: dict[str, Decimal] = field(default_factory=dict)


@dataclass
class PortfolioSnapshot:
    """Current state of the portfolio / account."""

    balance: Decimal
    nav: Decimal
    unrealized_pl: Decimal
    drawdown_pct: Decimal
    max_drawdown_pct: Decimal
    open_trade_count: int
    cppi_multiplier: Decimal
    aggregate_risk_pct: Decimal


# ---------------------------------------------------------------------------
# Protocol interfaces
# ---------------------------------------------------------------------------


@runtime_checkable
class PositionSizer(Protocol):
    """Contract for computing position size given a signal and portfolio."""

    def calculate(
        self,
        signal: Signal,
        portfolio: PortfolioSnapshot,
        config: dict,
    ) -> PositionSizeResult: ...


@runtime_checkable
class RiskManager(Protocol):
    """Contract for enforcing risk limits before order execution."""

    def check_risk_limits(
        self,
        signal: Signal,
        portfolio: PortfolioSnapshot,
    ) -> tuple[bool, str]: ...

    def get_portfolio_state(self) -> PortfolioSnapshot: ...
