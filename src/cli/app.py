"""APEX CLI entry point (T046).

Click-based CLI with group structure for the APEX Multi-Agent EUR/USD
Trading Platform.

Usage::

    apex [--verbose] [--config path] <command> [options]
"""

from __future__ import annotations

import click

from src.cli.commands import backtest, run, setup, signal, status, trade


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging")
@click.option(
    "--config",
    type=click.Path(),
    default=None,
    help="Path to config file",
)
@click.pass_context
def cli(ctx: click.Context, verbose: bool, config: str | None) -> None:
    """APEX Multi-Agent EUR/USD Trading Platform."""
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["config"] = config


cli.add_command(run.run)
cli.add_command(setup.setup)
cli.add_command(signal.signal)
cli.add_command(trade.trade)
cli.add_command(status.status)
cli.add_command(backtest.backtest)

if __name__ == "__main__":
    cli()
