"""Backtesting and statistical validation protocol interfaces (T019).

Defines contracts for running strategy backtests and validating
results with deflated Sharpe ratio, probability of backtest
overfitting, and Monte-Carlo drawdown analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime
    from decimal import Decimal

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class BacktestResult:
    """Aggregate performance metrics from a single backtest run."""

    strategy_id: str
    total_return: Decimal
    sharpe_ratio: Decimal
    max_drawdown: Decimal
    win_rate: Decimal
    profit_factor: Decimal
    num_trades: int
    trades: list[Any] = field(default_factory=list)


@dataclass
class ValidationResult:
    """Statistical validation output for backtest robustness."""

    dsr: Decimal  # deflated Sharpe ratio
    dsr_pass: bool
    pbo: Decimal  # probability of backtest overfitting
    pbo_pass: bool
    mc_max_dd_95: Decimal  # Monte-Carlo 95th percentile max drawdown
    mc_pass: bool
    overall_pass: bool


# ---------------------------------------------------------------------------
# Protocol interfaces
# ---------------------------------------------------------------------------


@runtime_checkable
class BacktestRunner(Protocol):
    """Contract for executing a strategy backtest over historical data."""

    def run(
        self,
        strategy_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> BacktestResult: ...


@runtime_checkable
class StatisticalValidator(Protocol):
    """Contract for statistically validating backtest results."""

    def validate(self, result: BacktestResult) -> ValidationResult: ...
