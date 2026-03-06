"""Portfolio state management (T064, T115).

Tracks portfolio-level metrics required by the position sizer:
drawdown, aggregate risk, CPPI status, correlation state, and
concurrent trade limits.

Composes :class:`CPPIManager` and :class:`CorrelationBreaker` so that
position-sizing layers can query a single :class:`PortfolioManager`
instance for all risk state.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import structlog

from src.risk.correlation import CorrelationBreaker
from src.risk.cppi import CPPIManager

if TYPE_CHECKING:
    from src.config.settings import RiskConfig

log = structlog.get_logger("apex.risk")


# ---------------------------------------------------------------------------
# Snapshot dataclass (returned by get_snapshot / update_from_account)
# ---------------------------------------------------------------------------


@dataclass
class PortfolioSnapshot:
    """Immutable point-in-time view of portfolio risk state."""

    balance: Decimal
    nav: Decimal
    unrealized_pl: Decimal
    drawdown_pct: Decimal
    max_drawdown_pct: Decimal
    open_trade_count: int
    cppi_multiplier: Decimal
    aggregate_risk_pct: Decimal
    peak_equity: Decimal
    open_strategies: list[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


# ---------------------------------------------------------------------------
# Portfolio manager
# ---------------------------------------------------------------------------


class PortfolioManager:
    """Track portfolio state: drawdown, correlations, aggregate risk, CPPI.

    This class is the single source of truth for risk state that the
    :class:`PositionSizer` queries at each sizing step.
    """

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self, config: RiskConfig) -> None:
        self._config = config
        self.cppi = CPPIManager(config)
        self.correlation = CorrelationBreaker(
            window=21,
            pairwise_threshold=config.correlation_pairwise_threshold,
            pca_threshold=config.correlation_pca_threshold,
            pairwise_reduction=config.correlation_pairwise_reduction,
            pca_reduction=config.correlation_pca_reduction,
        )
        self.max_concurrent_trades: int = config.max_concurrent_trades

        # Internal mutable state.
        self._balance: Decimal = Decimal("0")
        self._nav: Decimal = Decimal("0")
        self._unrealized_pl: Decimal = Decimal("0")
        self._peak_equity: Decimal = Decimal("0")
        self._max_drawdown_pct: Decimal = Decimal("0")
        self._open_trades: dict[str, Decimal] = {}  # strategy_id -> risk amount
        self._daily_returns: dict[str, list[float]] = defaultdict(list)

    # ------------------------------------------------------------------
    # Account synchronisation
    # ------------------------------------------------------------------

    def update_from_account(self, account_summary: dict) -> PortfolioSnapshot:
        """Refresh internal state from a broker account summary.

        Expected keys in *account_summary*:
            balance  (str | float | Decimal)
            nav      (str | float | Decimal)
            unrealizedPL  (str | float | Decimal)
            open_trades   (dict[str, float | Decimal])  strategy_id -> risk_amount

        Returns a fresh :class:`PortfolioSnapshot`.
        """
        self._balance = Decimal(str(account_summary.get("balance", "0")))
        self._nav = Decimal(str(account_summary.get("nav", self._balance)))
        self._unrealized_pl = Decimal(str(account_summary.get("unrealizedPL", "0")))

        # Update peak equity for drawdown tracking.
        if self._nav > self._peak_equity:
            self._peak_equity = self._nav

        # Synchronise open-trade map.
        raw_trades = account_summary.get("open_trades", {})
        self._open_trades = {
            str(k): Decimal(str(v)) for k, v in raw_trades.items()
        }

        log.info(
            "portfolio_updated",
            balance=str(self._balance),
            nav=str(self._nav),
            drawdown_pct=str(self.get_current_drawdown()),
            aggregate_risk_pct=str(self.get_aggregate_risk()),
            open_trade_count=len(self._open_trades),
        )

        return self.get_snapshot()

    # ------------------------------------------------------------------
    # Drawdown
    # ------------------------------------------------------------------

    def get_current_drawdown(self) -> Decimal:
        """Return the current drawdown as a positive decimal fraction.

        Drawdown = (peak - nav) / peak.  Returns ``Decimal('0')`` when
        peak equity has not been set or nav is at/above peak.
        """
        if self._peak_equity <= Decimal("0"):
            return Decimal("0")
        dd = (self._peak_equity - self._nav) / self._peak_equity
        return max(dd, Decimal("0"))

    # ------------------------------------------------------------------
    # Aggregate risk
    # ------------------------------------------------------------------

    def get_aggregate_risk(self) -> Decimal:
        """Return aggregate open risk as a fraction of the balance.

        ``aggregate_risk = sum(risk_amounts) / balance``.
        """
        if self._balance <= Decimal("0"):
            return Decimal("0")
        total_risk = sum(self._open_trades.values(), Decimal("0"))
        return total_risk / self._balance

    # ------------------------------------------------------------------
    # Trade gating
    # ------------------------------------------------------------------

    def can_open_trade(self, strategy_id: str) -> tuple[bool, str]:
        """Check whether a new trade is permitted.

        Rules:
        1. Maximum ``max_concurrent_trades`` open at once (one per
           active strategy).
        2. The same strategy may not have two simultaneous trades.
        3. CPPI must not be in halt state.
        4. Aggregate risk must remain below the configured maximum.

        Returns
        -------
        tuple[bool, str]:
            ``(True, "")`` if allowed, or ``(False, reason)`` otherwise.
        """
        # Rule 1 -- concurrent trade limit.
        if len(self._open_trades) >= self.max_concurrent_trades:
            reason = (
                f"max_concurrent_trades reached "
                f"({len(self._open_trades)}/{self.max_concurrent_trades})"
            )
            log.warning("trade_blocked", reason=reason, strategy=strategy_id)
            return False, reason

        # Rule 2 -- duplicate strategy.
        if strategy_id in self._open_trades:
            reason = f"strategy {strategy_id} already has an open trade"
            log.warning("trade_blocked", reason=reason, strategy=strategy_id)
            return False, reason

        # Rule 3 -- CPPI halt.
        dd = self.get_current_drawdown()
        if self.cppi.should_halt(dd):
            reason = f"CPPI halt: drawdown {dd:.4f} >= halt threshold"
            log.warning("trade_blocked", reason=reason, strategy=strategy_id)
            return False, reason

        # Rule 4 -- aggregate risk.
        if self.get_aggregate_risk() >= self._config.max_aggregate_risk:
            reason = (
                f"aggregate risk {self.get_aggregate_risk():.4f} "
                f">= limit {self._config.max_aggregate_risk}"
            )
            log.warning("trade_blocked", reason=reason, strategy=strategy_id)
            return False, reason

        return True, ""

    # ------------------------------------------------------------------
    # Daily returns (for correlation tracking)
    # ------------------------------------------------------------------

    def record_daily_returns(
        self, strategy_id: str, daily_return: float
    ) -> None:
        """Append a daily return observation for *strategy_id*.

        These returns are consumed by the :class:`CorrelationBreaker`
        when computing pairwise correlations and PCA concentration.
        """
        self._daily_returns[strategy_id].append(daily_return)
        log.debug(
            "daily_return_recorded",
            strategy=strategy_id,
            daily_return=f"{daily_return:.6f}",
            total_observations=len(self._daily_returns[strategy_id]),
        )

    def get_strategy_returns(self) -> dict[str, list[float]]:
        """Return a copy of the recorded daily returns by strategy."""
        return dict(self._daily_returns)

    # ------------------------------------------------------------------
    # Snapshot
    # ------------------------------------------------------------------

    def get_snapshot(self) -> PortfolioSnapshot:
        """Build and return an immutable :class:`PortfolioSnapshot`."""
        dd = self.get_current_drawdown()
        cppi_mult = self.cppi.get_multiplier(dd)

        # Track maximum drawdown seen so far.
        if dd > self._max_drawdown_pct:
            self._max_drawdown_pct = dd

        return PortfolioSnapshot(
            balance=self._balance,
            nav=self._nav,
            unrealized_pl=self._unrealized_pl,
            drawdown_pct=dd,
            max_drawdown_pct=self._max_drawdown_pct,
            open_trade_count=len(self._open_trades),
            cppi_multiplier=cppi_mult,
            aggregate_risk_pct=self.get_aggregate_risk(),
            peak_equity=self._peak_equity,
            open_strategies=list(self._open_trades.keys()),
        )

    # ------------------------------------------------------------------
    # Trade lifecycle helpers
    # ------------------------------------------------------------------

    def register_open_trade(
        self, strategy_id: str, risk_amount: Decimal
    ) -> None:
        """Record that a trade has been opened for *strategy_id*."""
        self._open_trades[strategy_id] = risk_amount
        log.info(
            "trade_registered",
            strategy=strategy_id,
            risk_amount=str(risk_amount),
            open_trade_count=len(self._open_trades),
        )

    def register_closed_trade(self, strategy_id: str) -> None:
        """Remove the trade for *strategy_id* from the open-trade map."""
        removed = self._open_trades.pop(strategy_id, None)
        log.info(
            "trade_closed",
            strategy=strategy_id,
            risk_released=str(removed) if removed else "0",
            open_trade_count=len(self._open_trades),
        )
