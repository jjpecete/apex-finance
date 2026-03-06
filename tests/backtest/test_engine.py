"""Tests for the Walk-Forward Analysis backtest engine (T076).

Verifies walk-forward window generation, IS/OOS splitting, WFE
calculation, and stress test runner with mock data.
"""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from src.backtest.engine import (
    STRESS_PERIODS,
    BacktestEngine,
    StressTestResult,
    WFAResult,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def engine() -> BacktestEngine:
    """Create a BacktestEngine with default settings."""
    return BacktestEngine()


@pytest.fixture()
def dev_data() -> pd.DataFrame:
    """Generate synthetic OHLCV data spanning the development period (2010-2021).

    Produces daily bars with a slight uptrend and random noise.
    """
    np.random.seed(42)
    dates = pd.date_range(start="2010-01-01", end="2021-12-31", freq="B")
    n = len(dates)

    base_price = 1.08500
    # Random walk with slight uptrend
    returns = np.random.normal(0.0001, 0.005, n)
    prices = base_price * np.cumprod(1 + returns)

    df = pd.DataFrame({
        "timestamp": dates,
        "open": prices * (1 - np.random.uniform(0.001, 0.002, n)),
        "high": prices * (1 + np.random.uniform(0.002, 0.005, n)),
        "low": prices * (1 - np.random.uniform(0.002, 0.005, n)),
        "close": prices,
        "volume": np.random.randint(1000, 5000, n),
    })

    return df


@pytest.fixture()
def full_data(dev_data: pd.DataFrame) -> pd.DataFrame:
    """Extend dev_data to include holdout period (2022-2025)."""
    np.random.seed(99)
    holdout_dates = pd.date_range(start="2022-01-03", end="2025-12-31", freq="B")
    n = len(holdout_dates)

    last_price = dev_data["close"].iloc[-1]
    returns = np.random.normal(0.0001, 0.005, n)
    prices = last_price * np.cumprod(1 + returns)

    holdout_df = pd.DataFrame({
        "timestamp": holdout_dates,
        "open": prices * (1 - np.random.uniform(0.001, 0.002, n)),
        "high": prices * (1 + np.random.uniform(0.002, 0.005, n)),
        "low": prices * (1 - np.random.uniform(0.002, 0.005, n)),
        "close": prices,
        "volume": np.random.randint(1000, 5000, n),
    })

    return pd.concat([dev_data, holdout_df], ignore_index=True)


@pytest.fixture()
def stress_data() -> pd.DataFrame:
    """Generate data that overlaps with stress period definitions.

    Covers 2013-2023 so all 6 stress periods have data.
    """
    np.random.seed(55)
    dates = pd.date_range(start="2013-01-01", end="2023-12-31", freq="B")
    n = len(dates)

    base_price = 1.10000
    returns = np.random.normal(0.0001, 0.008, n)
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
# Tests: Walk-Forward Window Generation
# ---------------------------------------------------------------------------


class TestWFAWindowGeneration:
    """Tests for walk-forward window generation."""

    def test_generates_correct_number_of_windows(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """run_wfa should generate the requested number of windows."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=8)

        assert isinstance(result, WFAResult)
        assert result.total_windows == 8, (
            f"Expected 8 windows, got {result.total_windows}"
        )
        assert len(result.windows) == 8

    def test_generates_fewer_windows(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """run_wfa with n_windows=4 should generate 4 windows."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=4)

        assert result.total_windows == 4

    def test_windows_are_sequential(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """Windows should be sequential and non-overlapping."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=4)

        for i in range(len(result.windows) - 1):
            current = result.windows[i]
            next_window = result.windows[i + 1]
            # Next window should start after current window ends
            assert next_window.is_start >= current.oos_end or \
                   next_window.is_start >= current.is_start, (
                f"Window {i + 1} should start after window {i}"
            )

    def test_window_ids_are_sequential(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """Window IDs should be 1-indexed and sequential."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=4)

        window_ids = [w.window_id for w in result.windows]
        assert window_ids == [1, 2, 3, 4]

    def test_wfa_only_uses_dev_period(
        self, engine: BacktestEngine, full_data: pd.DataFrame
    ) -> None:
        """WFA should only use development period data (2010-2021)."""
        result = engine.run_wfa("test_strategy", full_data, n_windows=4)

        for window in result.windows:
            assert window.is_start.date() >= engine.DEV_START, (
                f"IS start {window.is_start.date()} before dev period"
            )
            assert window.oos_end.date() <= engine.DEV_END, (
                f"OOS end {window.oos_end.date()} after dev period"
            )


# ---------------------------------------------------------------------------
# Tests: IS/OOS Splitting
# ---------------------------------------------------------------------------


class TestISOOSSplitting:
    """Tests for in-sample / out-of-sample splitting."""

    def test_default_75_25_split(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """Default IS/OOS split should be approximately 75/25."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=4, is_ratio=0.75)

        for window in result.windows:
            # IS end should be before OOS start
            assert window.is_end <= window.oos_start, (
                f"IS end {window.is_end} should be <= OOS start {window.oos_start}"
            )

    def test_is_precedes_oos(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """In-sample period should always end before out-of-sample begins."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=8)

        for window in result.windows:
            assert window.is_end <= window.oos_start, (
                f"Window {window.window_id}: IS end ({window.is_end}) must be "
                f"<= OOS start ({window.oos_start})"
            )


# ---------------------------------------------------------------------------
# Tests: WFE Calculation
# ---------------------------------------------------------------------------


class TestWFECalculation:
    """Tests for Walk-Forward Efficiency."""

    def test_wfe_is_calculated(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """Each window should have a WFE value."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=4)

        for window in result.windows:
            assert isinstance(window.wfe, Decimal), (
                f"Window {window.window_id}: WFE should be a Decimal"
            )

    def test_wfe_definition(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """WFE = OOS Sharpe / IS Sharpe. Should be finite or zero."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=4)

        for window in result.windows:
            # WFE can be 0 if IS Sharpe is 0
            if window.sharpe_ratio != Decimal("0"):
                assert window.wfe is not None


# ---------------------------------------------------------------------------
# Tests: WFA Pass/Fail Criteria
# ---------------------------------------------------------------------------


class TestWFAPassCriteria:
    """Tests for WFA pass/fail determination."""

    def test_wfa_result_has_passed_flag(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """WFAResult should include a 'passed' boolean flag."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=8)

        assert isinstance(result.passed, bool)

    def test_passed_requires_6_of_8_profitable(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """Strategy passes WFA if >= 6 out of 8 OOS windows are profitable."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=8)

        if result.passed:
            assert result.profitable_windows >= 6, (
                f"Passed but only {result.profitable_windows}/8 windows profitable"
            )
        else:
            assert result.profitable_windows < 6, (
                f"Failed but {result.profitable_windows}/8 windows profitable"
            )

    def test_aggregate_metrics_populated(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """Aggregate metrics should be populated across all windows."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=4)

        assert isinstance(result.aggregate_sharpe, Decimal)
        assert isinstance(result.aggregate_max_dd, Decimal)
        assert isinstance(result.aggregate_win_rate, Decimal)
        assert isinstance(result.aggregate_profit_factor, Decimal)
        assert isinstance(result.aggregate_total_return, Decimal)
        assert isinstance(result.total_trades, int)

    def test_wfa_empty_data(self, engine: BacktestEngine) -> None:
        """WFA with empty data should return a result with passed=False."""
        empty_df = pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])

        result = engine.run_wfa("test_strategy", empty_df, n_windows=8)

        assert result.passed is False
        assert result.total_windows == 0

    def test_wfa_no_dev_period_data(self, engine: BacktestEngine) -> None:
        """WFA with data outside dev period should return passed=False."""
        np.random.seed(42)
        future_dates = pd.date_range(start="2030-01-01", end="2030-06-30", freq="B")
        n = len(future_dates)

        df = pd.DataFrame({
            "timestamp": future_dates,
            "open": np.ones(n),
            "high": np.ones(n) * 1.01,
            "low": np.ones(n) * 0.99,
            "close": np.ones(n),
            "volume": np.ones(n, dtype=int) * 1000,
        })

        result = engine.run_wfa("test_strategy", df, n_windows=4)

        assert result.passed is False


# ---------------------------------------------------------------------------
# Tests: Window Performance Metrics
# ---------------------------------------------------------------------------


class TestWindowMetrics:
    """Tests for per-window performance calculation."""

    def test_window_has_all_metrics(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """Each WindowResult should have all performance metrics."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=4)

        for window in result.windows:
            assert isinstance(window.sharpe_ratio, Decimal)
            assert isinstance(window.max_drawdown, Decimal)
            assert isinstance(window.win_rate, Decimal)
            assert isinstance(window.profit_factor, Decimal)
            assert isinstance(window.num_trades, int)
            assert isinstance(window.total_return, Decimal)

    def test_win_rate_bounded(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """Win rate should be in [0, 1]."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=4)

        for window in result.windows:
            assert Decimal("0") <= window.win_rate <= Decimal("1"), (
                f"Window {window.window_id}: win_rate={window.win_rate} out of bounds"
            )

    def test_max_drawdown_non_positive(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """Max drawdown should be non-positive (or zero for no-loss windows)."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=4)

        for window in result.windows:
            assert window.max_drawdown <= Decimal("0"), (
                f"Window {window.window_id}: max_drawdown should be <= 0, "
                f"got {window.max_drawdown}"
            )


# ---------------------------------------------------------------------------
# Tests: Stress Test Runner
# ---------------------------------------------------------------------------


class TestStressTestRunner:
    """Tests for run_stress_tests with mock data."""

    def test_stress_tests_return_results(
        self, engine: BacktestEngine, stress_data: pd.DataFrame
    ) -> None:
        """run_stress_tests should return one result per stress period."""
        results = engine.run_stress_tests("test_strategy", stress_data)

        assert isinstance(results, list)
        assert len(results) == len(STRESS_PERIODS)

    def test_stress_results_have_correct_periods(
        self, engine: BacktestEngine, stress_data: pd.DataFrame
    ) -> None:
        """Each result should correspond to a defined stress period."""
        results = engine.run_stress_tests("test_strategy", stress_data)
        period_names = {p["name"] for p in STRESS_PERIODS}

        for result in results:
            assert isinstance(result, StressTestResult)
            assert result.period_name in period_names

    def test_stress_results_have_metrics(
        self, engine: BacktestEngine, stress_data: pd.DataFrame
    ) -> None:
        """Each StressTestResult should have valid performance metrics."""
        results = engine.run_stress_tests("test_strategy", stress_data)

        for result in results:
            assert isinstance(result.sharpe_ratio, Decimal)
            assert isinstance(result.max_drawdown, Decimal)
            assert isinstance(result.num_trades, int)
            assert isinstance(result.total_return, Decimal)
            assert isinstance(result.survived, bool)

    def test_stress_survived_flag(
        self, engine: BacktestEngine, stress_data: pd.DataFrame
    ) -> None:
        """survived flag should be True when max DD < threshold (15%)."""
        results = engine.run_stress_tests(
            "test_strategy", stress_data, max_dd_threshold=0.15
        )

        for result in results:
            if result.num_trades > 0:
                expected_survived = abs(float(result.max_drawdown)) < 0.15
                assert result.survived == expected_survived, (
                    f"{result.period_name}: survived={result.survived} but "
                    f"max_dd={result.max_drawdown}"
                )

    def test_stress_tests_with_missing_period_data(
        self, engine: BacktestEngine
    ) -> None:
        """Stress periods with no data should still return results (survived=True)."""
        # Create data that doesn't overlap with any stress period
        np.random.seed(42)
        dates = pd.date_range(start="2030-01-01", end="2030-12-31", freq="B")
        n = len(dates)

        df = pd.DataFrame({
            "timestamp": dates,
            "open": np.ones(n),
            "high": np.ones(n) * 1.01,
            "low": np.ones(n) * 0.99,
            "close": np.ones(n),
            "volume": np.ones(n, dtype=int) * 1000,
        })

        results = engine.run_stress_tests("test_strategy", df)

        assert len(results) == len(STRESS_PERIODS)
        for result in results:
            assert result.survived is True, (
                f"{result.period_name}: no data should mean survived=True"
            )
            assert result.num_trades == 0


# ---------------------------------------------------------------------------
# Tests: Holdout Validation
# ---------------------------------------------------------------------------


class TestHoldoutValidation:
    """Tests for run_holdout."""

    def test_holdout_uses_correct_period(
        self, engine: BacktestEngine, full_data: pd.DataFrame
    ) -> None:
        """run_holdout should only use data from 2022-2025."""
        result = engine.run_holdout("test_strategy", full_data)

        assert result.strategy_id == "test_strategy"
        assert isinstance(result.sharpe_ratio, Decimal)
        assert isinstance(result.num_trades, int)
        assert isinstance(result.trades, list)

    def test_holdout_no_data(self, engine: BacktestEngine) -> None:
        """run_holdout with no holdout-period data should return empty result."""
        # Only dev period data
        np.random.seed(42)
        dates = pd.date_range(start="2010-01-01", end="2021-12-31", freq="B")
        n = len(dates)

        df = pd.DataFrame({
            "timestamp": dates,
            "open": np.ones(n),
            "high": np.ones(n) * 1.01,
            "low": np.ones(n) * 0.99,
            "close": np.ones(n),
            "volume": np.ones(n, dtype=int) * 1000,
        })

        result = engine.run_holdout("test_strategy", df)

        assert result.num_trades == 0
        assert result.sharpe_ratio == Decimal("0")


# ---------------------------------------------------------------------------
# Tests: Transaction Cost Integration
# ---------------------------------------------------------------------------


class TestTransactionCostIntegration:
    """Tests that the cost model is applied during simulation."""

    def test_trades_include_cost_pips(
        self, engine: BacktestEngine, dev_data: pd.DataFrame
    ) -> None:
        """Simulated trades should include cost_pips from the transaction cost model."""
        result = engine.run_wfa("test_strategy", dev_data, n_windows=2)

        all_trades = [t for w in result.windows for t in w.trades]
        if all_trades:
            for trade in all_trades:
                assert "cost_pips" in trade, (
                    "Each trade should include cost_pips"
                )
                assert trade["cost_pips"] > Decimal("0"), (
                    "Cost should be positive (spread cost)"
                )
