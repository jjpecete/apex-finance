"""Unit tests for PortfolioManager (risk/portfolio.py).

Tests drawdown tracking, aggregate risk, can_open_trade gating,
trade registration, daily return recording, and snapshot generation.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from src.config.settings import RiskConfig
from src.risk.portfolio import PortfolioManager, PortfolioSnapshot

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def risk_config() -> RiskConfig:
    return RiskConfig()


@pytest.fixture()
def pm(risk_config: RiskConfig) -> PortfolioManager:
    return PortfolioManager(risk_config)


# ---------------------------------------------------------------------------
# Tests: Initialization
# ---------------------------------------------------------------------------


class TestPortfolioManagerInit:
    """Tests for PortfolioManager initialization."""

    def test_initial_state(self, pm: PortfolioManager) -> None:
        """Fresh PortfolioManager should have zero balances."""
        snap = pm.get_snapshot()
        assert snap.balance == Decimal("0")
        assert snap.nav == Decimal("0")
        assert snap.drawdown_pct == Decimal("0")
        assert snap.open_trade_count == 0

    def test_max_concurrent_trades(self, pm: PortfolioManager) -> None:
        """Should use config value for max_concurrent_trades."""
        assert pm.max_concurrent_trades == 3  # default from RiskConfig


# ---------------------------------------------------------------------------
# Tests: update_from_account
# ---------------------------------------------------------------------------


class TestUpdateFromAccount:
    """Tests for update_from_account method."""

    def test_update_sets_balances(self, pm: PortfolioManager) -> None:
        """update_from_account should set balance, nav, unrealizedPL."""
        snap = pm.update_from_account({
            "balance": "50000.00",
            "nav": "50500.00",
            "unrealizedPL": "500.00",
        })
        assert snap.balance == Decimal("50000.00")
        assert snap.nav == Decimal("50500.00")
        assert snap.unrealized_pl == Decimal("500.00")

    def test_update_tracks_peak_equity(self, pm: PortfolioManager) -> None:
        """Peak equity should track the highest NAV seen."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        pm.update_from_account({"balance": "50000", "nav": "52000"})
        pm.update_from_account({"balance": "50000", "nav": "51000"})
        snap = pm.get_snapshot()
        assert snap.peak_equity == Decimal("52000")

    def test_update_syncs_open_trades(self, pm: PortfolioManager) -> None:
        """update_from_account should sync the open_trades dict."""
        pm.update_from_account({
            "balance": "50000",
            "nav": "50000",
            "open_trades": {"strategy_a": "500.0", "strategy_b": "300.0"},
        })
        snap = pm.get_snapshot()
        assert snap.open_trade_count == 2
        assert set(snap.open_strategies) == {"strategy_a", "strategy_b"}


# ---------------------------------------------------------------------------
# Tests: Drawdown tracking
# ---------------------------------------------------------------------------


class TestDrawdownTracking:
    """Tests for get_current_drawdown."""

    def test_no_drawdown_at_peak(self, pm: PortfolioManager) -> None:
        """Drawdown should be 0 when NAV equals peak equity."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        assert pm.get_current_drawdown() == Decimal("0")

    def test_drawdown_calculation(self, pm: PortfolioManager) -> None:
        """Drawdown should be (peak - nav) / peak."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        pm.update_from_account({"balance": "50000", "nav": "47500"})
        dd = pm.get_current_drawdown()
        # (50000 - 47500) / 50000 = 0.05
        assert dd == Decimal("0.05")

    def test_drawdown_zero_peak(self, pm: PortfolioManager) -> None:
        """Drawdown with zero peak equity should return 0."""
        assert pm.get_current_drawdown() == Decimal("0")

    def test_max_drawdown_tracked(self, pm: PortfolioManager) -> None:
        """Max drawdown should remember the largest drawdown."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        pm.update_from_account({"balance": "50000", "nav": "45000"})
        pm.get_snapshot()
        pm.update_from_account({"balance": "50000", "nav": "48000"})
        snap2 = pm.get_snapshot()
        # Max dd should still be 0.10 (from 50000 to 45000)
        assert snap2.max_drawdown_pct == Decimal("0.10")


# ---------------------------------------------------------------------------
# Tests: Aggregate risk
# ---------------------------------------------------------------------------


class TestAggregateRisk:
    """Tests for get_aggregate_risk."""

    def test_no_risk_no_trades(self, pm: PortfolioManager) -> None:
        """Zero trades should mean zero aggregate risk."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        assert pm.get_aggregate_risk() == Decimal("0")

    def test_aggregate_risk_calculation(self, pm: PortfolioManager) -> None:
        """Aggregate risk = sum(risk_amounts) / balance."""
        pm.update_from_account({
            "balance": "50000",
            "nav": "50000",
            "open_trades": {"s1": "750", "s2": "750"},
        })
        risk = pm.get_aggregate_risk()
        # 1500 / 50000 = 0.03
        assert risk == Decimal("0.03")

    def test_aggregate_risk_zero_balance(self, pm: PortfolioManager) -> None:
        """Zero balance should return zero risk."""
        assert pm.get_aggregate_risk() == Decimal("0")


# ---------------------------------------------------------------------------
# Tests: can_open_trade
# ---------------------------------------------------------------------------


class TestCanOpenTrade:
    """Tests for can_open_trade gating logic."""

    def test_allowed_when_fresh(self, pm: PortfolioManager) -> None:
        """Should allow trades on a fresh portfolio."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        allowed, reason = pm.can_open_trade("strategy_a")
        assert allowed is True
        assert reason == ""

    def test_blocked_max_concurrent(self, pm: PortfolioManager) -> None:
        """Should block when max_concurrent_trades is reached."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        pm.register_open_trade("s1", Decimal("500"))
        pm.register_open_trade("s2", Decimal("500"))
        pm.register_open_trade("s3", Decimal("500"))  # max=3

        allowed, reason = pm.can_open_trade("s4")
        assert allowed is False
        assert "max_concurrent_trades" in reason

    def test_blocked_duplicate_strategy(self, pm: PortfolioManager) -> None:
        """Should block duplicate strategy trades."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        pm.register_open_trade("strategy_a", Decimal("500"))

        allowed, reason = pm.can_open_trade("strategy_a")
        assert allowed is False
        assert "strategy_a" in reason

    def test_blocked_cppi_halt(self, pm: PortfolioManager) -> None:
        """Should block when CPPI halt threshold (15% DD) is reached."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        # Drop to 42000 -> 16% drawdown -> above 15% halt
        pm.update_from_account({"balance": "50000", "nav": "42000"})

        allowed, reason = pm.can_open_trade("strategy_a")
        assert allowed is False
        assert "CPPI halt" in reason

    def test_blocked_aggregate_risk(self, pm: PortfolioManager) -> None:
        """Should block when aggregate risk exceeds max_aggregate_risk (3%)."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        # Register trades with risk exceeding 3% of 50000 = 1500
        pm.register_open_trade("s1", Decimal("800"))
        pm.register_open_trade("s2", Decimal("800"))  # total = 1600 > 1500

        allowed, reason = pm.can_open_trade("s3")
        assert allowed is False
        assert "aggregate risk" in reason

    def test_allowed_after_trade_close(self, pm: PortfolioManager) -> None:
        """Closing a trade should free up the strategy slot."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        pm.register_open_trade("strategy_a", Decimal("500"))
        pm.register_closed_trade("strategy_a")

        allowed, _reason = pm.can_open_trade("strategy_a")
        assert allowed is True


# ---------------------------------------------------------------------------
# Tests: Trade lifecycle
# ---------------------------------------------------------------------------


class TestTradeLifecycle:
    """Tests for register_open_trade and register_closed_trade."""

    def test_register_open_trade(self, pm: PortfolioManager) -> None:
        """register_open_trade should add the strategy to the map."""
        pm.register_open_trade("strategy_a", Decimal("750"))
        snap = pm.get_snapshot()
        assert "strategy_a" in snap.open_strategies
        assert snap.open_trade_count == 1

    def test_register_closed_trade(self, pm: PortfolioManager) -> None:
        """register_closed_trade should remove the strategy."""
        pm.register_open_trade("strategy_a", Decimal("750"))
        pm.register_closed_trade("strategy_a")
        snap = pm.get_snapshot()
        assert "strategy_a" not in snap.open_strategies
        assert snap.open_trade_count == 0

    def test_close_nonexistent_trade(self, pm: PortfolioManager) -> None:
        """Closing a non-existent trade should not raise."""
        pm.register_closed_trade("nonexistent")
        snap = pm.get_snapshot()
        assert snap.open_trade_count == 0


# ---------------------------------------------------------------------------
# Tests: Daily returns
# ---------------------------------------------------------------------------


class TestDailyReturns:
    """Tests for daily return recording."""

    def test_record_daily_returns(self, pm: PortfolioManager) -> None:
        """record_daily_returns should accumulate return observations."""
        pm.record_daily_returns("strategy_a", 0.01)
        pm.record_daily_returns("strategy_a", -0.005)
        pm.record_daily_returns("strategy_b", 0.02)

        returns = pm.get_strategy_returns()
        assert "strategy_a" in returns
        assert len(returns["strategy_a"]) == 2
        assert "strategy_b" in returns
        assert len(returns["strategy_b"]) == 1

    def test_get_strategy_returns_is_dict(self, pm: PortfolioManager) -> None:
        """get_strategy_returns should return a dict keyed by strategy."""
        pm.record_daily_returns("s1", 0.01)
        pm.record_daily_returns("s2", 0.02)
        returns = pm.get_strategy_returns()
        assert isinstance(returns, dict)
        assert "s1" in returns
        assert "s2" in returns
        # Modifying the returned dict keys should not affect internal state
        returns["s3"] = [1.0]
        assert "s3" not in pm.get_strategy_returns()


# ---------------------------------------------------------------------------
# Tests: Snapshot
# ---------------------------------------------------------------------------


class TestSnapshot:
    """Tests for get_snapshot method."""

    def test_snapshot_types(self, pm: PortfolioManager) -> None:
        """Snapshot should have correct types for all fields."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        snap = pm.get_snapshot()
        assert isinstance(snap, PortfolioSnapshot)
        assert isinstance(snap.balance, Decimal)
        assert isinstance(snap.nav, Decimal)
        assert isinstance(snap.drawdown_pct, Decimal)
        assert isinstance(snap.cppi_multiplier, Decimal)
        assert isinstance(snap.aggregate_risk_pct, Decimal)
        assert isinstance(snap.open_trade_count, int)
        assert isinstance(snap.open_strategies, list)

    def test_snapshot_cppi_multiplier(self, pm: PortfolioManager) -> None:
        """CPPI multiplier should decrease as drawdown increases."""
        pm.update_from_account({"balance": "50000", "nav": "50000"})
        snap_no_dd = pm.get_snapshot()
        assert snap_no_dd.cppi_multiplier == Decimal("1")

        # 4% drawdown -> 0.75 multiplier
        pm.update_from_account({"balance": "50000", "nav": "48000"})
        snap_4pct = pm.get_snapshot()
        assert snap_4pct.cppi_multiplier == Decimal("0.75")
