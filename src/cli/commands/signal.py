"""APEX ``signal`` commands -- list, show, approve, reject, modify (T047, T055).

Usage::

    apex signal list [--status generated] [--limit 20] [--json]
    apex signal show <signal_id> [--json]
    apex signal approve <signal_id>
    apex signal reject <signal_id> --reason '...'
    apex signal modify <signal_id> [--sl 1.0800] [--tp 1.1200]
"""

from __future__ import annotations

import json
import sys

import click
import structlog
from rich.console import Console

from src.cli.formatters import format_signal_card, format_signal_table
from src.config.logging_setup import setup_logging

logger = structlog.get_logger("apex.cli.signal")
console = Console(stderr=True)
stdout = Console()

# Valid statuses drawn from SignalStatus enum
_SIGNAL_STATUSES = [
    "generated",
    "presented",
    "approved",
    "rejected",
    "modified",
    "executed",
    "expired",
]


def _init_database() -> None:
    """Initialize database connection from settings."""
    from src.config.settings import Settings
    from src.data.database import init_db

    settings = Settings.from_yaml()
    init_db(settings.database.url)


def _signal_to_dict(sig: object) -> dict:
    """Convert a Signal ORM model to a dict for formatters."""
    return {
        "id": str(sig.id),  # type: ignore[attr-defined]
        "timestamp": str(sig.created_at),  # type: ignore[attr-defined]
        "direction": sig.direction,  # type: ignore[attr-defined]
        "entry_price": str(sig.entry_price) if sig.entry_price else "N/A",  # type: ignore[attr-defined]
        "stop_loss": str(sig.stop_loss) if sig.stop_loss else "N/A",  # type: ignore[attr-defined]
        "take_profit": str(sig.take_profit) if sig.take_profit else "N/A",  # type: ignore[attr-defined]
        "confidence": float(sig.final_confidence) if sig.final_confidence else 0.0,  # type: ignore[attr-defined]
        "status": sig.status,  # type: ignore[attr-defined]
        "regime": sig.regime,  # type: ignore[attr-defined]
        "strategy_id": "N/A",
        "position_size_units": str(sig.position_size) if sig.position_size else "N/A",  # type: ignore[attr-defined]
        "component_scores": {
            "technical": float(sig.technical_score) if sig.technical_score else 0.0,  # type: ignore[attr-defined]
            "macro": float(sig.macro_score) if sig.macro_score else 0.0,  # type: ignore[attr-defined]
            "sentiment": float(sig.sentiment_score) if sig.sentiment_score else 0.0,  # type: ignore[attr-defined]
            "cross_asset": float(sig.cross_asset_score) if sig.cross_asset_score else 0.0,  # type: ignore[attr-defined]
            "meta_label": 0.0,
            "llm_modulation": float(sig.llm_conviction) if sig.llm_conviction else 0.0,  # type: ignore[attr-defined]
        },
    }


@click.group()
def signal() -> None:
    """Manage trading signals."""


@signal.command("list")
@click.option(
    "--status",
    "filter_status",
    type=click.Choice(_SIGNAL_STATUSES, case_sensitive=False),
    default=None,
    help="Filter signals by status",
)
@click.option("--limit", default=20, show_default=True, help="Max signals to return")
@click.option("--json", "as_json", is_flag=True, help="Output raw JSON")
@click.pass_context
def list_signals(
    ctx: click.Context,
    filter_status: str | None,
    limit: int,
    as_json: bool,
) -> None:
    """List trading signals."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    try:
        from src.data.database import get_session
        from src.data.repository import get_recent_signals, get_signals_by_status

        _init_database()

        with get_session() as session:
            if filter_status:
                db_signals = get_signals_by_status(session, filter_status, limit=limit)
            else:
                db_signals = get_recent_signals(session, limit=limit)

            signals = [_signal_to_dict(s) for s in db_signals]

        if as_json:
            stdout.print_json(json.dumps(signals))
        elif signals:
            stdout.print(format_signal_table(signals))
        else:
            console.print("[dim]No signals found.[/dim]")

        logger.info("signals_listed", count=len(signals), filter_status=filter_status)
    except Exception as exc:
        logger.error("signal_list_failed", error=str(exc))
        console.print(f"[red]Error listing signals:[/red] {exc}", highlight=False)
        sys.exit(3)


@signal.command("show")
@click.argument("signal_id")
@click.option("--json", "as_json", is_flag=True, help="Output raw JSON")
@click.pass_context
def show_signal(ctx: click.Context, signal_id: str, as_json: bool) -> None:
    """Show detailed signal information."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    try:
        from src.data.database import get_session
        from src.data.repository import get_signal

        _init_database()

        with get_session() as session:
            sig = get_signal(session, int(signal_id))
            if sig is None:
                console.print(f"[red]Signal {signal_id} not found.[/red]")
                sys.exit(1)
            signal_data = _signal_to_dict(sig)

        if as_json:
            stdout.print_json(json.dumps(signal_data))
        else:
            stdout.print(format_signal_card(signal_data))

        logger.info("signal_shown", signal_id=signal_id)
    except Exception as exc:
        logger.error("signal_show_failed", signal_id=signal_id, error=str(exc))
        console.print(f"[red]Error showing signal:[/red] {exc}", highlight=False)
        sys.exit(3)


@signal.command()
@click.argument("signal_id")
@click.pass_context
def approve(ctx: click.Context, signal_id: str) -> None:
    """Approve a signal for execution."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    try:
        from src.data.database import get_session
        from src.data.repository import get_signal, update_signal_status

        _init_database()

        with get_session() as session:
            sig = get_signal(session, int(signal_id))
            if sig is None:
                console.print(f"[red]Signal {signal_id} not found.[/red]")
                sys.exit(1)

            if sig.status not in ("generated", "presented", "modified"):
                console.print(
                    f"[red]Signal {signal_id} has status '{sig.status}' "
                    "and cannot be approved.[/red]"
                )
                sys.exit(1)

            update_signal_status(
                session, int(signal_id), "approved", user_action="approved"
            )

        console.print(f"[green]Signal {signal_id} approved.[/green]")
        logger.info("signal_approved", signal_id=signal_id)
    except Exception as exc:
        logger.error("signal_approve_failed", signal_id=signal_id, error=str(exc))
        console.print(f"[red]Error approving signal:[/red] {exc}", highlight=False)
        sys.exit(3)


@signal.command()
@click.argument("signal_id")
@click.option("--reason", required=True, help="Reason for rejection")
@click.pass_context
def reject(ctx: click.Context, signal_id: str, reason: str) -> None:
    """Reject a signal."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    try:
        from src.data.database import get_session
        from src.data.repository import get_signal, update_signal_status

        _init_database()

        with get_session() as session:
            sig = get_signal(session, int(signal_id))
            if sig is None:
                console.print(f"[red]Signal {signal_id} not found.[/red]")
                sys.exit(1)

            update_signal_status(
                session,
                int(signal_id),
                "rejected",
                user_action="rejected",
                user_notes=reason,
            )

        console.print(
            f"[yellow]Signal {signal_id} rejected.[/yellow] Reason: {reason}"
        )
        logger.info("signal_rejected", signal_id=signal_id, reason=reason)
    except Exception as exc:
        logger.error("signal_reject_failed", signal_id=signal_id, error=str(exc))
        console.print(f"[red]Error rejecting signal:[/red] {exc}", highlight=False)
        sys.exit(3)


@signal.command()
@click.argument("signal_id")
@click.option("--sl", type=float, default=None, help="New stop-loss price")
@click.option("--tp", type=float, default=None, help="New take-profit price")
@click.pass_context
def modify(
    ctx: click.Context, signal_id: str, sl: float | None, tp: float | None
) -> None:
    """Modify a signal's stop-loss and/or take-profit."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    if sl is None and tp is None:
        console.print("[red]Provide at least --sl or --tp to modify.[/red]")
        sys.exit(1)

    try:
        from decimal import Decimal

        from src.data.database import get_session
        from src.data.repository import get_signal, update_signal_status

        _init_database()

        with get_session() as session:
            sig = get_signal(session, int(signal_id))
            if sig is None:
                console.print(f"[red]Signal {signal_id} not found.[/red]")
                sys.exit(1)

            if sl is not None:
                sig.stop_loss = Decimal(str(sl))
            if tp is not None:
                sig.take_profit = Decimal(str(tp))

            update_signal_status(
                session, int(signal_id), "modified", user_action="modified"
            )

        parts: list[str] = []
        if sl is not None:
            parts.append(f"SL={sl}")
        if tp is not None:
            parts.append(f"TP={tp}")

        console.print(
            f"[cyan]Signal {signal_id} modified:[/cyan] {', '.join(parts)}"
        )
        logger.info("signal_modified", signal_id=signal_id, sl=sl, tp=tp)
    except Exception as exc:
        logger.error("signal_modify_failed", signal_id=signal_id, error=str(exc))
        console.print(f"[red]Error modifying signal:[/red] {exc}", highlight=False)
        sys.exit(3)
