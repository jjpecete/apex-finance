"""Backtest result reports (T081).

Generates structured report dicts from backtest and validation results,
suitable for downstream formatting by CLI formatters.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import structlog

if TYPE_CHECKING:
    from src.backtest.engine import StressTestResult, WFAResult
    from src.interfaces.backtest import BacktestResult, ValidationResult

logger = structlog.get_logger(__name__)


class BacktestReporter:
    """Generate structured backtest and validation reports.

    All methods return plain dicts that can be formatted by CLI formatters
    (e.g. src.cli.formatters) for terminal display, JSON export, or
    database storage.
    """

    # ------------------------------------------------------------------
    # WFA Summary
    # ------------------------------------------------------------------

    def generate_summary(self, result: WFAResult) -> dict[str, Any]:
        """Generate a per-window and aggregate performance summary.

        Args:
            result: WFAResult from BacktestEngine.run_wfa().

        Returns:
            Dict with 'strategy_id', 'windows', 'aggregate', and 'passed'.
        """
        window_reports: list[dict[str, Any]] = []

        for w in result.windows:
            window_reports.append({
                "window_id": w.window_id,
                "is_period": {
                    "start": w.is_start.isoformat(),
                    "end": w.is_end.isoformat(),
                },
                "oos_period": {
                    "start": w.oos_start.isoformat(),
                    "end": w.oos_end.isoformat(),
                },
                "sharpe_ratio": str(w.sharpe_ratio),
                "max_drawdown": str(w.max_drawdown),
                "win_rate": str(w.win_rate),
                "profit_factor": str(w.profit_factor),
                "num_trades": w.num_trades,
                "total_return_pips": str(w.total_return),
                "wfe": str(w.wfe),
                "profitable": w.total_return > Decimal("0"),
            })

        aggregate = {
            "sharpe_ratio": str(result.aggregate_sharpe),
            "max_drawdown": str(result.aggregate_max_dd),
            "win_rate": str(result.aggregate_win_rate),
            "profit_factor": str(result.aggregate_profit_factor),
            "total_return_pips": str(result.aggregate_total_return),
            "total_trades": result.total_trades,
            "profitable_windows": result.profitable_windows,
            "total_windows": result.total_windows,
        }

        report = {
            "report_type": "wfa_summary",
            "strategy_id": result.strategy_id,
            "generated_at": datetime.utcnow().isoformat(),
            "windows": window_reports,
            "aggregate": aggregate,
            "passed": result.passed,
        }

        logger.info(
            "wfa_summary_generated",
            strategy_id=result.strategy_id,
            n_windows=len(window_reports),
            passed=result.passed,
        )

        return report

    # ------------------------------------------------------------------
    # Holdout Summary
    # ------------------------------------------------------------------

    def generate_holdout_report(self, result: BacktestResult) -> dict[str, Any]:
        """Generate a holdout period performance report.

        Args:
            result: BacktestResult from BacktestEngine.run_holdout().

        Returns:
            Dict with holdout performance metrics.
        """
        trade_details: list[dict[str, Any]] = []

        for trade in result.trades:
            if isinstance(trade, dict):
                trade_details.append({
                    "entry_time": str(trade.get("entry_time", "")),
                    "exit_time": str(trade.get("exit_time", "")),
                    "direction": trade.get("direction", ""),
                    "entry_price": str(trade.get("entry_price", "")),
                    "exit_price": str(trade.get("exit_price", "")),
                    "pnl_pips": str(trade.get("pnl_pips", "")),
                })

        report = {
            "report_type": "holdout_validation",
            "strategy_id": result.strategy_id,
            "generated_at": datetime.utcnow().isoformat(),
            "metrics": {
                "sharpe_ratio": str(result.sharpe_ratio),
                "max_drawdown": str(result.max_drawdown),
                "win_rate": str(result.win_rate),
                "profit_factor": str(result.profit_factor),
                "total_return_pips": str(result.total_return),
                "num_trades": result.num_trades,
            },
            "trades": trade_details,
        }

        logger.info(
            "holdout_report_generated",
            strategy_id=result.strategy_id,
            num_trades=result.num_trades,
        )

        return report

    # ------------------------------------------------------------------
    # Stress Test Summary
    # ------------------------------------------------------------------

    def generate_stress_report(
        self,
        strategy_id: str,
        stress_results: list[StressTestResult],
    ) -> dict[str, Any]:
        """Generate a stress test summary report.

        Args:
            strategy_id: Strategy identifier.
            stress_results: List of StressTestResult from run_stress_tests().

        Returns:
            Dict with per-period stress results and overall survival status.
        """
        periods: list[dict[str, Any]] = []
        all_survived = True

        for sr in stress_results:
            period_report = {
                "period_name": sr.period_name,
                "start": str(sr.start),
                "end": str(sr.end),
                "sharpe_ratio": str(sr.sharpe_ratio),
                "max_drawdown": str(sr.max_drawdown),
                "num_trades": sr.num_trades,
                "total_return_pips": str(sr.total_return),
                "survived": sr.survived,
            }
            periods.append(period_report)
            if not sr.survived:
                all_survived = False

        report = {
            "report_type": "stress_test",
            "strategy_id": strategy_id,
            "generated_at": datetime.utcnow().isoformat(),
            "periods": periods,
            "all_survived": all_survived,
            "survival_rate": f"{sum(1 for s in stress_results if s.survived)}/{len(stress_results)}",
        }

        logger.info(
            "stress_report_generated",
            strategy_id=strategy_id,
            all_survived=all_survived,
        )

        return report

    # ------------------------------------------------------------------
    # Validation Report
    # ------------------------------------------------------------------

    def generate_validation_report(
        self,
        validation: ValidationResult,
        strategy_id: str = "",
    ) -> dict[str, Any]:
        """Generate a statistical validation report.

        Args:
            validation: ValidationResult from StatisticalValidator.validate().
            strategy_id: Optional strategy identifier for labeling.

        Returns:
            Dict with each test's result, threshold, and pass/fail status.
        """
        report = {
            "report_type": "statistical_validation",
            "strategy_id": strategy_id,
            "generated_at": datetime.utcnow().isoformat(),
            "tests": {
                "deflated_sharpe_ratio": {
                    "value": str(validation.dsr),
                    "threshold": "> 0.95",
                    "passed": validation.dsr_pass,
                },
                "probability_backtest_overfitting": {
                    "value": str(validation.pbo),
                    "threshold": "< 0.40",
                    "passed": validation.pbo_pass,
                },
                "monte_carlo_max_dd_95th": {
                    "value": str(validation.mc_max_dd_95),
                    "threshold": "< 0.15 (15%)",
                    "passed": validation.mc_pass,
                },
            },
            "overall_pass": validation.overall_pass,
        }

        logger.info(
            "validation_report_generated",
            strategy_id=strategy_id,
            overall_pass=validation.overall_pass,
        )

        return report

    # ------------------------------------------------------------------
    # Combined Report
    # ------------------------------------------------------------------

    def generate_full_report(
        self,
        wfa_result: WFAResult,
        validation: ValidationResult,
        holdout_result: BacktestResult | None = None,
        stress_results: list[StressTestResult] | None = None,
    ) -> dict[str, Any]:
        """Generate a combined report with all backtest components.

        Args:
            wfa_result: Walk-Forward Analysis result.
            validation: Statistical validation result.
            holdout_result: Optional holdout period result.
            stress_results: Optional stress test results.

        Returns:
            Dict combining WFA summary, validation, holdout, and stress reports.
        """
        strategy_id = wfa_result.strategy_id

        report: dict[str, Any] = {
            "report_type": "full_backtest",
            "strategy_id": strategy_id,
            "generated_at": datetime.utcnow().isoformat(),
            "wfa": self.generate_summary(wfa_result),
            "validation": self.generate_validation_report(validation, strategy_id),
        }

        if holdout_result is not None:
            report["holdout"] = self.generate_holdout_report(holdout_result)

        if stress_results is not None:
            report["stress"] = self.generate_stress_report(strategy_id, stress_results)

        # Overall verdict
        wfa_passed = wfa_result.passed
        val_passed = validation.overall_pass
        holdout_passed = holdout_result is not None and holdout_result.sharpe_ratio > Decimal("0")
        stress_passed = stress_results is not None and all(s.survived for s in stress_results)

        report["verdict"] = {
            "wfa_passed": wfa_passed,
            "validation_passed": val_passed,
            "holdout_passed": holdout_passed if holdout_result is not None else None,
            "stress_passed": stress_passed if stress_results is not None else None,
            "ready_for_paper_trading": wfa_passed and val_passed,
        }

        logger.info(
            "full_report_generated",
            strategy_id=strategy_id,
            ready_for_paper=wfa_passed and val_passed,
        )

        return report
