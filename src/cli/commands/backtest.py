"""APEX ``backtest`` commands -- run and validate backtests (T082).

Usage::

    apex backtest run --strategy A [--from 2024-01-01] [--to 2024-12-31] [--json]
    apex backtest validate [--json]
"""

from __future__ import annotations

import json
import sys
from datetime import datetime

import click
import structlog
from rich.console import Console

from src.cli.formatters import format_backtest_results, format_validation_results
from src.config.logging_setup import setup_logging

logger = structlog.get_logger("apex.cli.backtest")
console = Console(stderr=True)
stdout = Console()


@click.group()
def backtest() -> None:
    """Backtest commands."""


@backtest.command("run")
@click.option(
    "--strategy",
    type=click.Choice(["A", "B", "C", "all"], case_sensitive=False),
    required=True,
    help="Strategy to backtest",
)
@click.option(
    "--from",
    "from_date",
    type=str,
    default=None,
    help="Start date (YYYY-MM-DD)",
)
@click.option(
    "--to",
    "to_date",
    type=str,
    default=None,
    help="End date (YYYY-MM-DD)",
)
@click.option("--json", "as_json", is_flag=True, help="Output raw JSON")
@click.pass_context
def run_backtest(
    ctx: click.Context,
    strategy: str,
    from_date: str | None,
    to_date: str | None,
    as_json: bool,
) -> None:
    """Run a strategy backtest."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    # Parse dates
    try:
        if from_date:
            datetime.strptime(from_date, "%Y-%m-%d")
        if to_date:
            datetime.strptime(to_date, "%Y-%m-%d")
    except ValueError as exc:
        console.print(f"[red]Invalid date format:[/red] {exc}")
        sys.exit(1)

    strategies = ["A", "B", "C"] if strategy.upper() == "ALL" else [strategy.upper()]

    console.print(
        f"[bold cyan]APEX[/bold cyan] Backtesting "
        f"strateg{'ies' if len(strategies) > 1 else 'y'} "
        f"{', '.join(strategies)}..."
    )

    try:
        from src.backtest.engine import BacktestEngine
        from src.clients.yfinance_client import YFinanceClient

        engine = BacktestEngine()
        yf_client = YFinanceClient()

        # Fetch historical daily data from yfinance
        df = yf_client.fetch_candles("EUR_USD", "1d", count=5000)

        # Filter by date range if specified
        if from_date:
            df = df[df["timestamp"] >= from_date]
        if to_date:
            df = df[df["timestamp"] <= to_date]

        all_results: list[dict] = []

        for strat_id in strategies:
            wfa_result = engine.run_wfa(strat_id, df)
            result: dict = {
                "strategy_id": strat_id,
                "total_return": float(wfa_result.aggregate_total_return),
                "sharpe_ratio": float(wfa_result.aggregate_sharpe),
                "max_drawdown": float(wfa_result.aggregate_max_dd),
                "win_rate": float(wfa_result.aggregate_win_rate),
                "profit_factor": float(wfa_result.aggregate_profit_factor),
                "num_trades": wfa_result.total_trades,
            }
            all_results.append(result)

        if as_json:
            stdout.print_json(json.dumps(all_results))
        else:
            for result in all_results:
                stdout.print(format_backtest_results(result))

        logger.info(
            "backtest_complete",
            strategies=strategies,
            from_date=from_date,
            to_date=to_date,
        )
    except Exception as exc:
        logger.error("backtest_failed", error=str(exc))
        console.print(f"[red]Backtest error:[/red] {exc}", highlight=False)
        sys.exit(3)


@backtest.command("validate")
@click.option("--json", "as_json", is_flag=True, help="Output raw JSON")
@click.pass_context
def validate(ctx: click.Context, as_json: bool) -> None:
    """Run statistical validation on backtest results."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    console.print("[bold cyan]APEX[/bold cyan] Running statistical validation...")

    try:
        # TODO: Load most recent BacktestResult from repository
        # TODO: Instantiate StatisticalValidator from DI
        # TODO: Call validator.validate(result) -> ValidationResult
        # TODO: Convert ValidationResult to dict

        # Placeholder validation
        validation_data: dict = {
            "dsr": 0,
            "dsr_pass": False,
            "pbo": 0,
            "pbo_pass": False,
            "mc_max_dd_95": 0,
            "mc_pass": False,
            "overall_pass": False,
        }

        if as_json:
            stdout.print_json(json.dumps(validation_data))
        else:
            stdout.print(format_validation_results(validation_data))

        logger.info("validation_complete", overall_pass=validation_data["overall_pass"])
    except Exception as exc:
        logger.error("validation_failed", error=str(exc))
        console.print(f"[red]Validation error:[/red] {exc}", highlight=False)
        sys.exit(3)
