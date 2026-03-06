"""APEX ``status`` command -- display portfolio status panel (T065).

Usage::

    apex status [--json] [--demo]
"""

from __future__ import annotations

import json
import sys

import click
import structlog
from rich.console import Console

from src.cli.formatters import format_status_panel
from src.config.logging_setup import setup_logging

logger = structlog.get_logger("apex.cli.status")
console = Console(stderr=True)
stdout = Console()


@click.command()
@click.option("--json", "as_json", is_flag=True, help="Output raw JSON")
@click.option("--demo", is_flag=True, help="Use demo data (no OANDA account needed)")
@click.pass_context
def status(ctx: click.Context, as_json: bool, demo: bool) -> None:
    """Display portfolio status and risk metrics."""
    setup_logging(verbose=ctx.obj.get("verbose", False) if ctx.obj else False)

    try:
        from pathlib import Path

        from src.config.settings import Settings
        from src.pipeline.orchestrator import PipelineOrchestrator

        config_path = ctx.obj.get("config") if ctx.obj else None
        yaml_path = Path(config_path) if config_path else None
        settings = Settings.from_yaml(yaml_path)
        orchestrator = PipelineOrchestrator(settings, demo=demo)

        status_data = orchestrator.get_status()

        if as_json:
            stdout.print_json(json.dumps(status_data))
        else:
            stdout.print(format_status_panel(status_data))

        logger.info("status_displayed")
    except Exception as exc:
        logger.error("status_failed", error=str(exc))
        console.print(f"[red]Error fetching status:[/red] {exc}", highlight=False)
        sys.exit(2)
