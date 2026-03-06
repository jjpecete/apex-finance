"""Rich terminal formatters for APEX signal and trade cards (T045).

Provides color-coded panels, tables, and bar visualizations for
signals, trades, portfolio status, and backtest results.
"""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

_console = Console(stderr=True)


def _to_float(val: Any) -> float:
    """Safely coerce Decimal / str / None to float for display."""
    if val is None:
        return 0.0
    return float(val)


def _confidence_color(confidence: float) -> str:
    """Return Rich color tag based on confidence thresholds."""
    if confidence >= 0.7:
        return "green"
    if confidence >= 0.5:
        return "yellow"
    return "red"


def _pnl_color(value: float) -> str:
    """Return Rich color tag for profit/loss values."""
    if value > 0:
        return "green"
    if value < 0:
        return "red"
    return "white"


def _bar(value: float, width: int = 20) -> str:
    """Build a text bar using filled/empty block characters.

    ``value`` is expected in the 0-1 range.
    """
    filled = round(value * width)
    empty = width - filled
    return "\u2588" * filled + "\u2591" * empty


# ---------------------------------------------------------------------------
# Signal formatters
# ---------------------------------------------------------------------------


def format_signal_card(signal_data: dict) -> Panel:
    """Build a Rich Panel showing full signal details.

    Expected keys in *signal_data*: id, timestamp, strategy_id, regime,
    direction, entry_price, stop_loss, take_profit, risk_reward_ratio,
    position_size_units, position_size_pct, confidence, component_scores
    (dict with technical, macro, sentiment, cross_asset, meta_label,
    llm_modulation), risk_checks (list[str]), status, expiry.
    """
    sig = signal_data
    conf = _to_float(sig.get("confidence", 0))
    conf_color = _confidence_color(conf)
    direction = str(sig.get("direction", "")).upper()
    dir_color = "green" if direction == "LONG" else "red"

    lines: list[str] = []

    # Header info
    lines.append(f"[bold]Signal ID:[/bold]  {str(sig.get('id', 'N/A'))[:8]}")
    lines.append(f"[bold]Timestamp:[/bold] {sig.get('timestamp', 'N/A')}")
    lines.append(f"[bold]Strategy:[/bold]  {sig.get('strategy_id', 'N/A')}")
    lines.append(f"[bold]Regime:[/bold]    {sig.get('regime', 'N/A')}")
    lines.append(f"[bold]Direction:[/bold] [{dir_color}]{direction}[/{dir_color}]")
    lines.append("")

    # Price levels
    lines.append(f"[bold]Entry:[/bold]  {sig.get('entry_price', 'N/A')}")
    lines.append(f"[bold]SL:[/bold]     {sig.get('stop_loss', 'N/A')}")
    lines.append(f"[bold]TP:[/bold]     {sig.get('take_profit', 'N/A')}")
    lines.append(f"[bold]R:R:[/bold]    {sig.get('risk_reward_ratio', 'N/A')}")
    lines.append("")

    # Position sizing
    size_pct = sig.get("position_size_pct", "N/A")
    lines.append(
        f"[bold]Position:[/bold] {sig.get('position_size_units', 'N/A')} units "
        f"({size_pct}%)"
    )
    lines.append("")

    # Confidence
    lines.append(
        f"[bold]Confidence:[/bold] [{conf_color}]{conf:.2%}[/{conf_color}]"
    )
    lines.append("")

    # Component scores with bar visualization
    scores: dict = sig.get("component_scores", {})
    if scores:
        lines.append("[bold]Component Scores:[/bold]")
        for name in (
            "technical",
            "macro",
            "sentiment",
            "cross_asset",
            "meta_label",
            "llm_modulation",
        ):
            val = _to_float(scores.get(name, 0))
            bar = _bar(val)
            lines.append(f"  {name:<16} {bar} {val:.2f}")
        lines.append("")

    # Risk checks
    checks = sig.get("risk_checks", [])
    if checks:
        lines.append("[bold]Risk Checks:[/bold]")
        for check in checks:
            lines.append(f"  [green]\u2713[/green] {check}")
        lines.append("")

    # Status / expiry / actions
    lines.append(f"[bold]Status:[/bold] {sig.get('status', 'N/A')}")
    lines.append(f"[bold]Expiry:[/bold] {sig.get('expiry', 'N/A')}")
    lines.append("")
    lines.append(
        "[dim]Actions: apex signal approve <id> | reject <id> --reason '...' "
        "| modify <id> --sl ... --tp ...[/dim]"
    )

    return Panel(
        "\n".join(lines),
        title="[bold cyan]APEX Signal[/bold cyan]",
        border_style="cyan",
        expand=False,
    )


def format_signal_table(signals: list[dict]) -> Table:
    """Build a Rich Table listing signals in summary form."""
    table = Table(title="Signals", show_lines=False, expand=False)
    table.add_column("ID", style="dim", width=8)
    table.add_column("Timestamp", width=20)
    table.add_column("Direction", width=10)
    table.add_column("Entry", justify="right", width=10)
    table.add_column("Confidence", justify="right", width=12)
    table.add_column("Status", width=12)

    for sig in signals:
        conf = _to_float(sig.get("confidence", 0))
        conf_color = _confidence_color(conf)
        direction = str(sig.get("direction", "")).upper()
        dir_color = "green" if direction == "LONG" else "red"

        table.add_row(
            str(sig.get("id", ""))[:8],
            str(sig.get("timestamp", "")),
            f"[{dir_color}]{direction}[/{dir_color}]",
            str(sig.get("entry_price", "")),
            f"[{conf_color}]{conf:.2%}[/{conf_color}]",
            str(sig.get("status", "")),
        )

    return table


# ---------------------------------------------------------------------------
# Trade formatters
# ---------------------------------------------------------------------------


def format_trade_table(trades: list[dict]) -> Table:
    """Build a Rich Table listing trades in summary form."""
    table = Table(title="Trades", show_lines=False, expand=False)
    table.add_column("Trade ID", style="dim", width=10)
    table.add_column("Signal", style="dim", width=8)
    table.add_column("Direction", width=10)
    table.add_column("Entry", justify="right", width=10)
    table.add_column("Current", justify="right", width=10)
    table.add_column("P&L", justify="right", width=12)
    table.add_column("Status", width=10)

    for tr in trades:
        pnl = _to_float(tr.get("pnl_usd") or tr.get("unrealized_pl", 0))
        pnl_c = _pnl_color(pnl)
        direction = str(tr.get("direction", "")).upper()
        dir_color = "green" if direction == "LONG" else "red"

        table.add_row(
            str(tr.get("id", "")),
            str(tr.get("signal_id", ""))[:8],
            f"[{dir_color}]{direction}[/{dir_color}]",
            str(tr.get("entry_price", "")),
            str(tr.get("current_price", "-")),
            f"[{pnl_c}]{pnl:+.2f}[/{pnl_c}]",
            str(tr.get("status", "")),
        )

    return table


def format_trade_card(trade: dict) -> Panel:
    """Build a Rich Panel showing detailed trade information."""
    tr = trade
    pnl = _to_float(tr.get("pnl_usd") or tr.get("unrealized_pl", 0))
    pnl_c = _pnl_color(pnl)
    direction = str(tr.get("direction", "")).upper()
    dir_color = "green" if direction == "LONG" else "red"

    lines: list[str] = []
    lines.append(f"[bold]Trade ID:[/bold]   {tr.get('id', 'N/A')}")
    lines.append(f"[bold]Signal ID:[/bold]  {str(tr.get('signal_id', 'N/A'))[:8]}")
    lines.append(f"[bold]Pair:[/bold]       {tr.get('pair', 'EUR_USD')}")
    lines.append(f"[bold]Direction:[/bold]  [{dir_color}]{direction}[/{dir_color}]")
    lines.append("")
    lines.append(f"[bold]Entry:[/bold]   {tr.get('entry_price', 'N/A')}")
    lines.append(f"[bold]Current:[/bold] {tr.get('current_price', 'N/A')}")
    lines.append(f"[bold]SL:[/bold]      {tr.get('stop_loss', 'N/A')}")
    lines.append(f"[bold]TP:[/bold]      {tr.get('take_profit', 'N/A')}")
    lines.append(f"[bold]Size:[/bold]    {tr.get('position_size', 'N/A')} units")
    lines.append("")
    lines.append(f"[bold]P&L:[/bold]     [{pnl_c}]{pnl:+.2f} USD[/{pnl_c}]")
    pnl_pips = tr.get("pnl_pips")
    if pnl_pips is not None:
        pips_val = _to_float(pnl_pips)
        lines.append(
            f"[bold]Pips:[/bold]    [{_pnl_color(pips_val)}]{pips_val:+.1f}[/{_pnl_color(pips_val)}]"
        )
    lines.append("")
    lines.append(f"[bold]Status:[/bold]  {tr.get('status', 'N/A')}")
    lines.append(f"[bold]Opened:[/bold]  {tr.get('entry_time', 'N/A')}")
    if tr.get("exit_time"):
        lines.append(f"[bold]Closed:[/bold]  {tr['exit_time']}")
    if tr.get("exit_reason"):
        lines.append(f"[bold]Reason:[/bold]  {tr['exit_reason']}")

    return Panel(
        "\n".join(lines),
        title="[bold cyan]APEX Trade[/bold cyan]",
        border_style="cyan",
        expand=False,
    )


# ---------------------------------------------------------------------------
# Status formatter
# ---------------------------------------------------------------------------


def format_status_panel(status_data: dict) -> Panel:
    """Build a Rich Panel showing portfolio status and risk metrics."""
    sd = status_data

    lines: list[str] = []
    lines.append("[bold underline]Portfolio Status[/bold underline]")
    lines.append("")

    balance = _to_float(sd.get("balance", 0))
    nav = _to_float(sd.get("nav", 0))
    upl = _to_float(sd.get("unrealized_pl", 0))
    upl_c = _pnl_color(upl)

    lines.append(f"[bold]Balance:[/bold]       ${balance:,.2f}")
    lines.append(f"[bold]NAV:[/bold]           ${nav:,.2f}")
    lines.append(
        f"[bold]Unrealized P&L:[/bold] [{upl_c}]{upl:+,.2f}[/{upl_c}]"
    )
    lines.append("")

    dd = _to_float(sd.get("drawdown_pct", 0))
    max_dd = _to_float(sd.get("max_drawdown_pct", 0))
    lines.append(f"[bold]Drawdown:[/bold]      {dd:.2%}")
    lines.append(f"[bold]Max Drawdown:[/bold]  {max_dd:.2%}")
    lines.append("")

    lines.append(f"[bold]Open Trades:[/bold]   {sd.get('open_trade_count', 0)}")
    lines.append(f"[bold]CPPI Mult:[/bold]     {sd.get('cppi_multiplier', 'N/A')}")
    agg_risk = _to_float(sd.get("aggregate_risk_pct", 0))
    lines.append(f"[bold]Aggregate Risk:[/bold] {agg_risk:.2%}")

    return Panel(
        "\n".join(lines),
        title="[bold cyan]APEX Status[/bold cyan]",
        border_style="cyan",
        expand=False,
    )


# ---------------------------------------------------------------------------
# Backtest formatters
# ---------------------------------------------------------------------------


def format_backtest_results(results: dict) -> Panel:
    """Build a Rich Panel showing backtest summary metrics."""
    r = results

    total_return = _to_float(r.get("total_return", 0))
    ret_c = _pnl_color(total_return)

    lines: list[str] = []
    lines.append("[bold underline]Backtest Results[/bold underline]")
    lines.append("")
    lines.append(f"[bold]Strategy:[/bold]      {r.get('strategy_id', 'N/A')}")
    lines.append(
        f"[bold]Total Return:[/bold]  [{ret_c}]{total_return:+.2%}[/{ret_c}]"
    )
    lines.append(f"[bold]Sharpe Ratio:[/bold]  {r.get('sharpe_ratio', 'N/A')}")
    lines.append(f"[bold]Max Drawdown:[/bold]  {_to_float(r.get('max_drawdown', 0)):.2%}")
    lines.append(f"[bold]Win Rate:[/bold]      {_to_float(r.get('win_rate', 0)):.2%}")
    lines.append(f"[bold]Profit Factor:[/bold] {r.get('profit_factor', 'N/A')}")
    lines.append(f"[bold]Num Trades:[/bold]    {r.get('num_trades', 0)}")

    return Panel(
        "\n".join(lines),
        title="[bold cyan]APEX Backtest[/bold cyan]",
        border_style="cyan",
        expand=False,
    )


def format_validation_results(validation: dict) -> Panel:
    """Build a Rich Panel showing statistical validation output."""
    v = validation

    def _pass_icon(passed: bool) -> str:
        return "[green]\u2713 PASS[/green]" if passed else "[red]\u2717 FAIL[/red]"

    lines: list[str] = []
    lines.append("[bold underline]Statistical Validation[/bold underline]")
    lines.append("")
    lines.append(
        f"[bold]Deflated Sharpe (DSR):[/bold] {v.get('dsr', 'N/A')}  "
        f"{_pass_icon(v.get('dsr_pass', False))}"
    )
    lines.append(
        f"[bold]Prob. BT Overfit (PBO):[/bold] {v.get('pbo', 'N/A')}  "
        f"{_pass_icon(v.get('pbo_pass', False))}"
    )
    lines.append(
        f"[bold]MC Max DD 95th:[/bold]         {v.get('mc_max_dd_95', 'N/A')}  "
        f"{_pass_icon(v.get('mc_pass', False))}"
    )
    lines.append("")
    overall = v.get("overall_pass", False)
    lines.append(
        f"[bold]Overall:[/bold] {_pass_icon(overall)}"
    )

    border = "green" if overall else "red"
    return Panel(
        "\n".join(lines),
        title="[bold cyan]APEX Validation[/bold cyan]",
        border_style=border,
        expand=False,
    )
