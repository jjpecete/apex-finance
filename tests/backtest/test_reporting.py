"""Tests for backtest report generation (reporting.py).

Tests WFA summary, holdout report, stress report, validation report,
and full combined report generation with mock data.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import pytest

from src.backtest.engine import StressTestResult, WFAResult, WindowResult
from src.backtest.reporting import BacktestReporter
from src.interfaces.backtest import BacktestResult, ValidationResult

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def reporter() -> BacktestReporter:
    return BacktestReporter()


@pytest.fixture()
def wfa_result() -> WFAResult:
    """Create a WFA result with 2 windows."""
    windows = [
        WindowResult(
            window_id=1,
            is_start=datetime(2010, 1, 1),
            is_end=datetime(2013, 12, 31),
            oos_start=datetime(2014, 1, 1),
            oos_end=datetime(2014, 12, 31),
            sharpe_ratio=Decimal("1.50"),
            max_drawdown=Decimal("-50.0"),
            win_rate=Decimal("0.55"),
            profit_factor=Decimal("1.80"),
            num_trades=25,
            total_return=Decimal("200.0"),
            wfe=Decimal("0.80"),
        ),
        WindowResult(
            window_id=2,
            is_start=datetime(2015, 1, 1),
            is_end=datetime(2018, 12, 31),
            oos_start=datetime(2019, 1, 1),
            oos_end=datetime(2019, 12, 31),
            sharpe_ratio=Decimal("0.80"),
            max_drawdown=Decimal("-80.0"),
            win_rate=Decimal("0.48"),
            profit_factor=Decimal("1.20"),
            num_trades=30,
            total_return=Decimal("-20.0"),
            wfe=Decimal("0.50"),
        ),
    ]
    return WFAResult(
        strategy_id="test_strategy",
        windows=windows,
        profitable_windows=1,
        total_windows=2,
        aggregate_sharpe=Decimal("1.10"),
        aggregate_max_dd=Decimal("-80.0"),
        aggregate_win_rate=Decimal("0.52"),
        aggregate_profit_factor=Decimal("1.50"),
        aggregate_total_return=Decimal("180.0"),
        total_trades=55,
        passed=False,
    )


@pytest.fixture()
def backtest_result() -> BacktestResult:
    return BacktestResult(
        strategy_id="test_strategy",
        total_return=Decimal("500.0"),
        sharpe_ratio=Decimal("1.80"),
        max_drawdown=Decimal("-100.0"),
        win_rate=Decimal("0.55"),
        profit_factor=Decimal("1.75"),
        num_trades=100,
        trades=[
            {
                "entry_time": "2023-01-15 10:00:00",
                "exit_time": "2023-01-16 14:00:00",
                "direction": "LONG",
                "entry_price": "1.08500",
                "exit_price": "1.09000",
                "pnl_pips": "50.0",
            }
        ],
    )


@pytest.fixture()
def validation_result() -> ValidationResult:
    return ValidationResult(
        dsr=Decimal("0.97"),
        dsr_pass=True,
        pbo=Decimal("0.25"),
        pbo_pass=True,
        mc_max_dd_95=Decimal("0.10"),
        mc_pass=True,
        overall_pass=True,
    )


@pytest.fixture()
def stress_results() -> list[StressTestResult]:
    return [
        StressTestResult(
            period_name="COVID Crash",
            start=date(2020, 3, 1),
            end=date(2020, 3, 31),
            sharpe_ratio=Decimal("-0.50"),
            max_drawdown=Decimal("-120.0"),
            num_trades=5,
            total_return=Decimal("-60.0"),
            survived=True,
        ),
        StressTestResult(
            period_name="SVB Collapse",
            start=date(2023, 3, 1),
            end=date(2023, 3, 31),
            sharpe_ratio=Decimal("0.20"),
            max_drawdown=Decimal("-30.0"),
            num_trades=3,
            total_return=Decimal("10.0"),
            survived=True,
        ),
    ]


# ---------------------------------------------------------------------------
# Tests: WFA Summary
# ---------------------------------------------------------------------------


class TestWFASummary:
    """Tests for generate_summary."""

    def test_summary_structure(
        self, reporter: BacktestReporter, wfa_result: WFAResult
    ) -> None:
        """Summary should contain expected top-level keys."""
        report = reporter.generate_summary(wfa_result)
        assert report["report_type"] == "wfa_summary"
        assert report["strategy_id"] == "test_strategy"
        assert "generated_at" in report
        assert "windows" in report
        assert "aggregate" in report
        assert "passed" in report

    def test_summary_window_count(
        self, reporter: BacktestReporter, wfa_result: WFAResult
    ) -> None:
        """Number of windows in report should match input."""
        report = reporter.generate_summary(wfa_result)
        assert len(report["windows"]) == 2

    def test_summary_window_fields(
        self, reporter: BacktestReporter, wfa_result: WFAResult
    ) -> None:
        """Each window report should have required fields."""
        report = reporter.generate_summary(wfa_result)
        for w in report["windows"]:
            assert "window_id" in w
            assert "is_period" in w
            assert "oos_period" in w
            assert "sharpe_ratio" in w
            assert "win_rate" in w
            assert "profitable" in w
            assert "wfe" in w

    def test_summary_aggregate_fields(
        self, reporter: BacktestReporter, wfa_result: WFAResult
    ) -> None:
        """Aggregate section should have all metric keys."""
        report = reporter.generate_summary(wfa_result)
        agg = report["aggregate"]
        assert "sharpe_ratio" in agg
        assert "max_drawdown" in agg
        assert "win_rate" in agg
        assert "profit_factor" in agg
        assert "total_return_pips" in agg
        assert "total_trades" in agg
        assert "profitable_windows" in agg
        assert "total_windows" in agg

    def test_summary_profitable_flag(
        self, reporter: BacktestReporter, wfa_result: WFAResult
    ) -> None:
        """Window profitable flag should match total_return sign."""
        report = reporter.generate_summary(wfa_result)
        assert report["windows"][0]["profitable"] is True   # 200.0 > 0
        assert report["windows"][1]["profitable"] is False   # -20.0 < 0


# ---------------------------------------------------------------------------
# Tests: Holdout Report
# ---------------------------------------------------------------------------


class TestHoldoutReport:
    """Tests for generate_holdout_report."""

    def test_holdout_report_structure(
        self, reporter: BacktestReporter, backtest_result: BacktestResult
    ) -> None:
        """Holdout report should have expected keys."""
        report = reporter.generate_holdout_report(backtest_result)
        assert report["report_type"] == "holdout_validation"
        assert report["strategy_id"] == "test_strategy"
        assert "metrics" in report
        assert "trades" in report
        assert report["metrics"]["num_trades"] == 100

    def test_holdout_trade_details(
        self, reporter: BacktestReporter, backtest_result: BacktestResult
    ) -> None:
        """Trade details should be included in holdout report."""
        report = reporter.generate_holdout_report(backtest_result)
        assert len(report["trades"]) == 1
        assert report["trades"][0]["direction"] == "LONG"


# ---------------------------------------------------------------------------
# Tests: Stress Report
# ---------------------------------------------------------------------------


class TestStressReport:
    """Tests for generate_stress_report."""

    def test_stress_report_structure(
        self, reporter: BacktestReporter, stress_results: list[StressTestResult]
    ) -> None:
        """Stress report should have expected keys."""
        report = reporter.generate_stress_report("test_strategy", stress_results)
        assert report["report_type"] == "stress_test"
        assert report["strategy_id"] == "test_strategy"
        assert len(report["periods"]) == 2
        assert report["survival_rate"] == "2/2"
        assert report["all_survived"] is True

    def test_stress_report_failed_survival(self, reporter: BacktestReporter) -> None:
        """Report with a failed stress period should show all_survived=False."""
        results = [
            StressTestResult(
                period_name="Crash",
                start=date(2020, 3, 1),
                end=date(2020, 3, 31),
                sharpe_ratio=Decimal("-2.0"),
                max_drawdown=Decimal("-500.0"),
                num_trades=10,
                total_return=Decimal("-200.0"),
                survived=False,
            ),
        ]
        report = reporter.generate_stress_report("strat", results)
        assert report["all_survived"] is False
        assert report["survival_rate"] == "0/1"


# ---------------------------------------------------------------------------
# Tests: Validation Report
# ---------------------------------------------------------------------------


class TestValidationReport:
    """Tests for generate_validation_report."""

    def test_validation_report_structure(
        self, reporter: BacktestReporter, validation_result: ValidationResult
    ) -> None:
        """Validation report should have all 3 test results."""
        report = reporter.generate_validation_report(validation_result, "test")
        assert report["report_type"] == "statistical_validation"
        assert "tests" in report
        assert "deflated_sharpe_ratio" in report["tests"]
        assert "probability_backtest_overfitting" in report["tests"]
        assert "monte_carlo_max_dd_95th" in report["tests"]
        assert report["overall_pass"] is True


# ---------------------------------------------------------------------------
# Tests: Full Combined Report
# ---------------------------------------------------------------------------


class TestFullReport:
    """Tests for generate_full_report."""

    def test_full_report_structure(
        self,
        reporter: BacktestReporter,
        wfa_result: WFAResult,
        validation_result: ValidationResult,
        backtest_result: BacktestResult,
        stress_results: list[StressTestResult],
    ) -> None:
        """Full report should combine all sub-reports."""
        report = reporter.generate_full_report(
            wfa_result=wfa_result,
            validation=validation_result,
            holdout_result=backtest_result,
            stress_results=stress_results,
        )
        assert report["report_type"] == "full_backtest"
        assert "wfa" in report
        assert "validation" in report
        assert "holdout" in report
        assert "stress" in report
        assert "verdict" in report

    def test_full_report_verdict(
        self,
        reporter: BacktestReporter,
        wfa_result: WFAResult,
        validation_result: ValidationResult,
    ) -> None:
        """Verdict should summarize pass/fail status."""
        report = reporter.generate_full_report(
            wfa_result=wfa_result,
            validation=validation_result,
        )
        verdict = report["verdict"]
        assert "wfa_passed" in verdict
        assert "validation_passed" in verdict
        assert "ready_for_paper_trading" in verdict
        assert verdict["holdout_passed"] is None  # No holdout provided
        assert verdict["stress_passed"] is None   # No stress provided

    def test_full_report_without_optional(
        self,
        reporter: BacktestReporter,
        wfa_result: WFAResult,
        validation_result: ValidationResult,
    ) -> None:
        """Full report without holdout or stress should still work."""
        report = reporter.generate_full_report(
            wfa_result=wfa_result,
            validation=validation_result,
        )
        assert "holdout" not in report
        assert "stress" not in report
