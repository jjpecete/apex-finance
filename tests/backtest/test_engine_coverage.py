"""Additional coverage tests for the Walk-Forward Analysis backtest engine.

Covers _evaluate_window, _simulate_trades, run_wfa edge paths,
run_stress_tests with partial data, and run_holdout with valid data.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from src.backtest.engine import BacktestEngine, StressTestResult, WindowResult

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def engine() -> BacktestEngine:
    return BacktestEngine()


def _make_dev_data(n_years: int = 12, seed: int = 42) -> pd.DataFrame:
    """Generate synthetic daily OHLCV data spanning the development period."""
    np.random.seed(seed)
    dates = pd.date_range(start="2010-01-01", end=f"{2010 + n_years - 1}-12-31", freq="B")
    n = len(dates)
    base_price = 1.08500
    returns = np.random.normal(0.0001, 0.005, n)
    prices = base_price * np.cumprod(1 + returns)

    return pd.DataFrame({
        "timestamp": dates,
        "open": prices * (1 - np.random.uniform(0.001, 0.002, n)),
        "high": prices * (1 + np.random.uniform(0.002, 0.005, n)),
        "low": prices * (1 - np.random.uniform(0.002, 0.005, n)),
        "close": prices,
        "volume": np.random.randint(1000, 5000, n),
    })


# ---------------------------------------------------------------------------
# Tests: _evaluate_window
# ---------------------------------------------------------------------------


class TestEvaluateWindow:
    """Tests for the internal _evaluate_window method."""

    def test_empty_trades(self, engine: BacktestEngine) -> None:
        """Empty trade list should return zero metrics."""
        result = engine._evaluate_window([])
        assert result["sharpe_ratio"] == Decimal("0")
        assert result["max_drawdown"] == Decimal("0")
        assert result["win_rate"] == Decimal("0")
        assert result["profit_factor"] == Decimal("0")
        assert result["total_return"] == Decimal("0")
        assert result["num_trades"] == 0

    def test_single_winning_trade(self, engine: BacktestEngine) -> None:
        """Single winning trade should have win_rate=1 and positive return."""
        trades = [{"pnl_pips": 50.0}]
        result = engine._evaluate_window(trades)
        assert result["win_rate"] == Decimal("1.0")
        assert result["total_return"] == Decimal("50.0")
        assert result["num_trades"] == 1
        assert result["max_drawdown"] == Decimal("0")

    def test_single_losing_trade(self, engine: BacktestEngine) -> None:
        """Single losing trade should have win_rate=0 and negative return."""
        trades = [{"pnl_pips": -30.0}]
        result = engine._evaluate_window(trades)
        assert result["win_rate"] == Decimal("0.0")
        assert result["total_return"] == Decimal("-30.0")
        assert result["num_trades"] == 1

    def test_mixed_trades(self, engine: BacktestEngine) -> None:
        """Mixed trade results should compute correct metrics."""
        trades = [
            {"pnl_pips": 20.0},
            {"pnl_pips": -10.0},
            {"pnl_pips": 15.0},
            {"pnl_pips": -5.0},
        ]
        result = engine._evaluate_window(trades)
        assert result["num_trades"] == 4
        assert result["win_rate"] == Decimal("0.5")
        assert result["total_return"] == Decimal("20.0")
        # Profit factor = gross_profit / gross_loss = 35 / 15
        expected_pf = round(35.0 / 15.0, 4)
        assert float(result["profit_factor"]) == pytest.approx(expected_pf, rel=0.01)

    def test_all_winners_profit_factor(self, engine: BacktestEngine) -> None:
        """All winners should produce profit_factor = 999.9999 (capped inf)."""
        trades = [{"pnl_pips": 10.0}, {"pnl_pips": 20.0}]
        result = engine._evaluate_window(trades)
        assert result["profit_factor"] == Decimal("999.9999")

    def test_max_drawdown_negative(self, engine: BacktestEngine) -> None:
        """Max drawdown should be non-positive for losing sequences."""
        trades = [
            {"pnl_pips": 50.0},
            {"pnl_pips": -80.0},
            {"pnl_pips": 10.0},
        ]
        result = engine._evaluate_window(trades)
        assert result["max_drawdown"] < Decimal("0")

    def test_sharpe_ratio_sign(self, engine: BacktestEngine) -> None:
        """Positive net PnL should produce a positive Sharpe ratio."""
        trades = [
            {"pnl_pips": 20.0},
            {"pnl_pips": 15.0},
            {"pnl_pips": 25.0},
            {"pnl_pips": 10.0},
        ]
        result = engine._evaluate_window(trades)
        assert result["sharpe_ratio"] > Decimal("0")


# ---------------------------------------------------------------------------
# Tests: _simulate_trades
# ---------------------------------------------------------------------------


class TestSimulateTrades:
    """Tests for the internal _simulate_trades method."""

    def test_empty_data(self, engine: BacktestEngine) -> None:
        """Empty DataFrame should produce no trades."""
        df = pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
        assert engine._simulate_trades("test", df) == []

    def test_short_data(self, engine: BacktestEngine) -> None:
        """Data with fewer than 20 rows should produce no trades."""
        np.random.seed(42)
        dates = pd.date_range(start="2015-01-01", periods=15, freq="B")
        df = pd.DataFrame({
            "timestamp": dates,
            "open": np.ones(15),
            "high": np.ones(15) * 1.01,
            "low": np.ones(15) * 0.99,
            "close": np.ones(15),
            "volume": np.ones(15, dtype=int) * 1000,
        })
        assert engine._simulate_trades("test", df) == []

    def test_sufficient_data_produces_trades(self, engine: BacktestEngine) -> None:
        """Data with enough rows and price variation should produce trades."""
        np.random.seed(42)
        dates = pd.date_range(start="2015-01-01", periods=100, freq="B")
        n = len(dates)
        prices = 1.08 + np.cumsum(np.random.normal(0.0003, 0.005, n))
        df = pd.DataFrame({
            "timestamp": dates,
            "open": prices - 0.001,
            "high": prices + 0.003,
            "low": prices - 0.003,
            "close": prices,
            "volume": np.ones(n, dtype=int) * 1000,
        })
        trades = engine._simulate_trades("test", df)
        assert len(trades) > 0
        for t in trades:
            assert "pnl_pips" in t
            assert "entry_price" in t
            assert "exit_price" in t
            assert "direction" in t
            assert t["direction"] in ("LONG", "SHORT")
            assert "cost_pips" in t

    def test_trade_has_cost_pips(self, engine: BacktestEngine) -> None:
        """Each trade should include a positive cost_pips from the cost model."""
        np.random.seed(99)
        dates = pd.date_range(start="2015-01-01", periods=80, freq="B")
        n = len(dates)
        prices = 1.10 + np.cumsum(np.random.normal(0.0005, 0.005, n))
        df = pd.DataFrame({
            "timestamp": dates,
            "open": prices - 0.001,
            "high": prices + 0.003,
            "low": prices - 0.003,
            "close": prices,
            "volume": np.ones(n, dtype=int) * 1000,
        })
        trades = engine._simulate_trades("test", df)
        if trades:
            for t in trades:
                assert t["cost_pips"] > Decimal("0")


# ---------------------------------------------------------------------------
# Tests: run_wfa edge cases
# ---------------------------------------------------------------------------


class TestRunWFAEdgeCases:
    """Additional run_wfa tests for edge coverage."""

    def test_custom_min_profitable_windows(self) -> None:
        """Engine with custom min_profitable_windows should apply that threshold."""
        engine = BacktestEngine(min_profitable_windows=2)
        data = _make_dev_data()
        result = engine.run_wfa("test", data, n_windows=4)
        # With 4 windows and threshold 2, it's easier to pass
        if result.profitable_windows >= 2:
            assert result.passed is True
        else:
            assert result.passed is False

    def test_wfa_strategy_id_preserved(self, engine: BacktestEngine) -> None:
        """WFA result should preserve the strategy_id."""
        data = _make_dev_data()
        result = engine.run_wfa("my_strategy_alpha", data, n_windows=4)
        assert result.strategy_id == "my_strategy_alpha"

    def test_wfa_two_windows(self, engine: BacktestEngine) -> None:
        """WFA with only 2 windows should work."""
        data = _make_dev_data()
        result = engine.run_wfa("test", data, n_windows=2)
        assert result.total_windows == 2

    def test_wfa_is_ratio_50_50(self, engine: BacktestEngine) -> None:
        """WFA with 50/50 IS/OOS split should work."""
        data = _make_dev_data()
        result = engine.run_wfa("test", data, n_windows=4, is_ratio=0.50)
        assert result.total_windows == 4

    def test_wfa_aggregate_trades_count(self, engine: BacktestEngine) -> None:
        """total_trades should equal sum of per-window trades."""
        data = _make_dev_data()
        result = engine.run_wfa("test", data, n_windows=4)
        sum(w.num_trades for w in result.windows)
        # total_trades is from the aggregate evaluation, which re-evaluates all trades
        all_trades_count = sum(len(w.trades) for w in result.windows)
        assert result.total_trades == all_trades_count


# ---------------------------------------------------------------------------
# Tests: run_stress_tests edge paths
# ---------------------------------------------------------------------------


class TestRunStressTestsEdge:
    """Additional stress test edge cases."""

    def test_stress_with_partial_overlap(self, engine: BacktestEngine) -> None:
        """Data overlapping only some stress periods should return results for all 6."""
        np.random.seed(42)
        # Only overlaps with COVID (March 2020) and SVB (March 2023)
        dates = pd.date_range(start="2019-06-01", end="2023-06-30", freq="B")
        n = len(dates)
        prices = 1.10 + np.cumsum(np.random.normal(0.0001, 0.005, n))
        df = pd.DataFrame({
            "timestamp": dates,
            "open": prices - 0.001,
            "high": prices + 0.003,
            "low": prices - 0.003,
            "close": prices,
            "volume": np.ones(n, dtype=int) * 1000,
        })
        results = engine.run_stress_tests("test", df)
        assert len(results) == 6
        for r in results:
            assert isinstance(r.survived, bool)

    def test_stress_custom_threshold(self, engine: BacktestEngine) -> None:
        """Custom max_dd_threshold should affect the survived flag."""
        np.random.seed(55)
        dates = pd.date_range(start="2013-01-01", end="2023-12-31", freq="B")
        n = len(dates)
        prices = 1.10 + np.cumsum(np.random.normal(0.0001, 0.008, n))
        df = pd.DataFrame({
            "timestamp": dates,
            "open": prices - 0.001,
            "high": prices + 0.003,
            "low": prices - 0.003,
            "close": prices,
            "volume": np.ones(n, dtype=int) * 1000,
        })
        # Very lenient threshold -- max_drawdown is in pips, so use a huge number
        results = engine.run_stress_tests("test", df, max_dd_threshold=100000.0)
        for r in results:
            assert r.survived is True


# ---------------------------------------------------------------------------
# Tests: run_holdout
# ---------------------------------------------------------------------------


class TestRunHoldoutCoverage:
    """Additional holdout tests."""

    def test_holdout_with_data(self, engine: BacktestEngine) -> None:
        """Holdout with valid 2022-2025 data should produce trades and metrics."""
        np.random.seed(42)
        dates = pd.date_range(start="2022-01-03", end="2025-12-31", freq="B")
        n = len(dates)
        prices = 1.10 + np.cumsum(np.random.normal(0.0002, 0.005, n))
        df = pd.DataFrame({
            "timestamp": dates,
            "open": prices - 0.001,
            "high": prices + 0.003,
            "low": prices - 0.003,
            "close": prices,
            "volume": np.ones(n, dtype=int) * 1000,
        })
        result = engine.run_holdout("holdout_strategy", df)
        assert result.strategy_id == "holdout_strategy"
        assert isinstance(result.sharpe_ratio, Decimal)
        assert result.num_trades > 0
        assert len(result.trades) > 0

    def test_holdout_empty_data(self, engine: BacktestEngine) -> None:
        """Holdout with empty DataFrame should return zero result."""
        df = pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
        result = engine.run_holdout("test", df)
        assert result.num_trades == 0
        assert result.sharpe_ratio == Decimal("0")


# ---------------------------------------------------------------------------
# Tests: WindowResult and WFAResult dataclasses
# ---------------------------------------------------------------------------


class TestDataclasses:
    """Verify dataclass construction."""

    def test_window_result_creation(self) -> None:
        """WindowResult should be creatable with all required fields."""
        wr = WindowResult(
            window_id=1,
            is_start=datetime(2010, 1, 1),
            is_end=datetime(2013, 12, 31),
            oos_start=datetime(2014, 1, 1),
            oos_end=datetime(2015, 12, 31),
            sharpe_ratio=Decimal("1.5"),
            max_drawdown=Decimal("-0.05"),
            win_rate=Decimal("0.55"),
            profit_factor=Decimal("1.8"),
            num_trades=42,
            total_return=Decimal("200.0"),
            wfe=Decimal("0.8"),
        )
        assert wr.window_id == 1
        assert wr.trades == []

    def test_stress_test_result_creation(self) -> None:
        """StressTestResult should be creatable."""
        from datetime import date
        str_result = StressTestResult(
            period_name="Test Period",
            start=date(2020, 3, 1),
            end=date(2020, 3, 31),
            sharpe_ratio=Decimal("-0.5"),
            max_drawdown=Decimal("-0.12"),
            num_trades=10,
            total_return=Decimal("-50.0"),
            survived=True,
        )
        assert str_result.period_name == "Test Period"
        assert str_result.survived is True
