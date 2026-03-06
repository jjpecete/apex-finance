"""APEX ``run`` command -- start or single-cycle the analysis pipeline (T048).

Usage::

    apex run          # start scheduler with 4H triggers
    apex run --once   # run a single analysis cycle and exit
    apex run --demo   # run with synthetic data (no OANDA needed)
"""

from __future__ import annotations

import sys
import threading

import click
import structlog
from rich.console import Console

from src.cli.formatters import format_signal_card
from src.config.logging_setup import setup_logging

logger = structlog.get_logger("apex.cli.run")
console = Console(stderr=True)
stdout = Console()


@click.command()
@click.option("--once", is_flag=True, help="Run single analysis cycle and exit")
@click.option("--demo", is_flag=True, help="Use synthetic data (no OANDA account needed)")
@click.pass_context
def run(ctx: click.Context, once: bool, demo: bool) -> None:
    """Start the APEX analysis pipeline."""
    verbose: bool = ctx.obj.get("verbose", False)
    config_path: str | None = ctx.obj.get("config")
    setup_logging(verbose=verbose)

    if once or demo:
        _run_single_cycle(config_path, demo=demo)
    else:
        _run_scheduler(config_path)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _run_single_cycle(config_path: str | None, *, demo: bool = False) -> None:
    """Execute one analysis pipeline cycle, display results, and exit."""
    mode = "DEMO" if demo else "LIVE"
    console.print(f"[bold cyan]APEX[/bold cyan] Running single analysis cycle ({mode})...")

    try:
        from pathlib import Path

        from src.config.settings import Settings
        from src.pipeline.orchestrator import PipelineOrchestrator

        yaml_path = Path(config_path) if config_path else None
        settings = Settings.from_yaml(yaml_path)
        orchestrator = PipelineOrchestrator(settings, demo=demo)

        # Check for economic events before running cycle
        orchestrator.check_and_inject_events()

        signals = orchestrator.run_cycle()

        if signals:
            for sig in signals:
                signal_data = PipelineOrchestrator.signal_to_dict(sig)
                stdout.print(format_signal_card(signal_data))
            # Persist signals to DB (if configured)
            orchestrator.persist_signals(signals)
        else:
            console.print("[dim]No signal generated in this cycle.[/dim]")

        logger.info("single_cycle_complete", signal_count=len(signals))
    except Exception as exc:
        logger.error("single_cycle_failed", error=str(exc))
        console.print(f"[red]Pipeline error:[/red] {exc}")
        sys.exit(3)


def _run_scheduler(config_path: str | None) -> None:
    """Start APScheduler with 4H candle-close triggers."""
    console.print(
        "[bold cyan]APEX[/bold cyan] Starting scheduler "
        "(4H candle-close triggers)..."
    )
    console.print("[dim]Press Ctrl+C to stop.[/dim]")

    try:
        from pathlib import Path

        from src.config.settings import Settings
        from src.pipeline.orchestrator import PipelineOrchestrator
        from src.scheduler.jobs import ApexScheduler

        yaml_path = Path(config_path) if config_path else None
        settings = Settings.from_yaml(yaml_path)
        orchestrator = PipelineOrchestrator(settings)

        scheduler = ApexScheduler(settings)
        scheduler.set_pipeline_callback(lambda: orchestrator.run_cycle())
        scheduler.set_event_callback(lambda: orchestrator.check_and_inject_events())
        scheduler.start()

        console.print("[green]Scheduler running.[/green] Waiting for next 4H trigger...")
        threading.Event().wait()
    except KeyboardInterrupt:
        console.print("\n[bold cyan]APEX[/bold cyan] Scheduler stopped.")
        logger.info("scheduler_stopped")
    except Exception as exc:
        logger.error("scheduler_failed", error=str(exc))
        console.print(f"[red]Scheduler error:[/red] {exc}")
        sys.exit(3)
