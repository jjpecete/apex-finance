"""APEX ``trade`` commands -- list, show, close (T056).

Usage::

    apex trade list [--state open] [--limit 20] [--json]
    apex trade show <trade_id> [--json]
    apex trade close <trade_id> [--units 5000]
"""

from __future__ import annotations

import json
import sys

import click
import structlog
from rich.console import Console

from src.cli.formatters import format_trade_card, format_trade_table
from src.config.logging_setup import setup_logging

logger = structlog.get_logger("apex.cli.trade")
console = Console(stderr=True)
stdout = Console()


def _init_database() -> None:
    """Initialize database connection from settings."""
    from src.config.settings import Settings
    from src.data.database import init_db

    settings = Settings.from_yaml()
    init_db(settings.database.url)


def _trade_to_dict(tr: object) -> dict:
    """Convert a Trade ORM model to a dict for formatters."""
    return {
        "id": str(tr.id),  # type: ignore[attr-defined]
        "signal_id": str(tr.signal_id),  # type: ignore[attr-defined]
        "pair": tr.pair,  # type: ignore[attr-defined]
        "direction": tr.direction,  # type: ignore[attr-defined]
        "entry_price": str(tr.entry_price),  # type: ignore[attr-defined]
        "current_price": str(tr.exit_price) if tr.exit_price else "-",  # type: ignore[attr-defined]
        "stop_loss": str(tr.stop_loss) if tr.stop_loss else "N/A",  # type: ignore[attr-defined]
        "take_profit": str(tr.take_profit) if tr.take_profit else "N/A",  # type: ignore[attr-defined]
        "position_size": str(tr.position_size) if tr.position_size else "N/A",  # type: ignore[attr-defined]
        "pnl_usd": float(tr.pnl_usd) if tr.pnl_usd else 0.0,  # type: ignore[attr-defined]
        "pnl_pips": float(tr.pnl_pips) if tr.pnl_pips else None,  # type: ignore[attr-defined]
        "status": tr.status,  # type: ignore[attr-defined]
        "entry_time": str(tr.entry_time),  # type: ignore[attr-defined]
        "exit_time": str(tr.exit_time) if tr.exit_time else None,  # type: ignore[attr-defined]
        "exit_reason": tr.exit_reason,  # type: ignore[attr-defined]
    }


@click.group()
def trade() -> None:
    """Manage trades."""


@trade.command("list")
@click.option(
    "--state",
    type=click.Choice(["open", "closed", "all"], case_sensitive=False),
    default="open",
    show_default=True,
    help="Filter trades by state",
)
@click.option("--limit", default=20, show_default=True, help="Max trades to return")
@click.option("--json", "as_json", is_flag=True, help="Output raw JSON")
@click.pass_context
def list_trades(
    ctx: click.Context, state: str, limit: int, as_json: bool
) -> None:
    """List trades."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    try:
        from src.data.database import get_session
        from src.data.repository import get_open_trades, get_trades

        _init_database()

        with get_session() as session:
            if state == "open":
                db_trades = get_open_trades(session)
            elif state == "closed":
                db_trades = get_trades(session, status="closed", limit=limit)
            else:
                db_trades = get_trades(session, limit=limit)

            trades = [_trade_to_dict(t) for t in db_trades]

        if as_json:
            stdout.print_json(json.dumps(trades))
        elif trades:
            stdout.print(format_trade_table(trades))
        else:
            console.print("[dim]No trades found.[/dim]")

        logger.info("trades_listed", count=len(trades), state=state)
    except Exception as exc:
        logger.error("trade_list_failed", error=str(exc))
        console.print(f"[red]Error listing trades:[/red] {exc}", highlight=False)
        sys.exit(3)


@trade.command("show")
@click.argument("trade_id")
@click.option("--json", "as_json", is_flag=True, help="Output raw JSON")
@click.pass_context
def show_trade(ctx: click.Context, trade_id: str, as_json: bool) -> None:
    """Show detailed trade information."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    try:
        from src.data.database import get_session
        from src.data.repository import get_trade

        _init_database()

        with get_session() as session:
            tr = get_trade(session, int(trade_id))
            if tr is None:
                console.print(f"[red]Trade {trade_id} not found.[/red]")
                sys.exit(1)
            trade_data = _trade_to_dict(tr)

        if as_json:
            stdout.print_json(json.dumps(trade_data))
        else:
            stdout.print(format_trade_card(trade_data))

        logger.info("trade_shown", trade_id=trade_id)
    except Exception as exc:
        logger.error("trade_show_failed", trade_id=trade_id, error=str(exc))
        console.print(f"[red]Error showing trade:[/red] {exc}", highlight=False)
        sys.exit(3)


@trade.command("close")
@click.argument("trade_id")
@click.option(
    "--units",
    type=int,
    default=None,
    help="Units to close (omit for full close)",
)
@click.pass_context
def close_trade(ctx: click.Context, trade_id: str, units: int | None) -> None:
    """Close an open trade (prompts for confirmation)."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    units_label = f"{units} units" if units else "all units"
    if not click.confirm(
        f"Close trade {trade_id} ({units_label})?", default=False
    ):
        console.print("[dim]Cancelled.[/dim]")
        return

    try:
        from src.config.settings import Settings

        settings = Settings.from_yaml()
        from src.clients.oanda import OandaClient

        client = OandaClient(
            api_key=settings.oanda.api_key,
            account_id=settings.oanda.account_id,
            base_url=settings.oanda.base_url,
        )
        result = client.close_trade(trade_id, units)

        console.print(
            f"[green]Trade {trade_id} closed ({units_label}).[/green]"
        )
        logger.info(
            "trade_closed", trade_id=trade_id, units=units, result=result
        )
    except Exception as exc:
        logger.error("trade_close_failed", trade_id=trade_id, error=str(exc))
        console.print(f"[red]Error closing trade:[/red] {exc}", highlight=False)
        sys.exit(2)
