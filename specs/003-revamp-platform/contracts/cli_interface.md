# Contract: CLI Interface

> Defines the command structure, argument formats, and output contracts for the APEX CLI application built with `click`.

## Entry Point

```
apex
```

The top-level `click.Group` that serves as the root command. Running `apex` with no arguments displays help text listing all available subcommands.

## Command Tree

```
apex
├── run [--once]
├── signal
│   ├── list [--status <status>] [--limit <n>] [--json]
│   ├── show <id> [--json]
│   ├── approve <id>
│   ├── reject <id> --reason "..."
│   └── modify <id> --sl <price> --tp <price>
├── trade
│   ├── list [--state <open|closed|all>] [--limit <n>] [--json]
│   ├── show <id> [--json]
│   └── close <id> [--units <n>]
├── status [--json]
└── backtest
    ├── run --strategy <A|B|C|all> [--from <date>] [--to <date>] [--json]
    └── validate [--json]
```

## Commands

### `apex run`

Start the main scheduler that triggers the signal generation pipeline.

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--once` | flag | `false` | Run a single analysis cycle and exit |

**Behavior**:
- Without `--once`: Starts the 4H scheduled trigger (at candle close times: 00:00, 04:00, 08:00, 12:00, 16:00, 20:00 UTC) and the event-driven trigger. Runs as a foreground process. Ctrl+C for graceful shutdown.
- With `--once`: Executes the full pipeline once, presents the signal card (if generated), then exits with code 0.

**Output**: Real-time status messages as the pipeline progresses. Signal card displayed when ready.

**Exit codes**:
| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Configuration error (missing env vars, DB connection) |
| 2 | OANDA connection failure |
| 3 | Pipeline error |

---

### `apex signal list`

List recent signals with their current status.

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--status` | choice | all | Filter by status: `GENERATED`, `PRESENTED`, `APPROVED`, `REJECTED`, `MODIFIED`, `EXECUTED`, `EXPIRED` |
| `--limit` | integer | 20 | Maximum number of signals to display |
| `--json` | flag | `false` | Output as JSON array |

**Default output** (human-readable table):

```
 ID       | Timestamp            | Direction | Entry   | Confidence | Status
──────────┼──────────────────────┼───────────┼─────────┼────────────┼──────────
 a1b2c3d4 | 2026-03-04 08:00 UTC | LONG      | 1.08234 | 0.72       | PRESENTED
 e5f6g7h8 | 2026-03-04 04:00 UTC | SHORT     | 1.08567 | 0.65       | EXECUTED
 i9j0k1l2 | 2026-03-03 20:00 UTC | LONG      | 1.08100 | 0.58       | EXPIRED
```

---

### `apex signal show <id>`

Display the full signal card for a specific signal.

| Argument | Type | Required | Description |
|----------|------|----------|-------------|
| `id` | string | yes | Signal UUID (short prefix accepted, minimum 8 characters) |

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--json` | flag | `false` | Output as JSON object |

**Default output** (rich terminal signal card):

```
╔══════════════════════════════════════════════════════════════╗
║                    APEX SIGNAL CARD                         ║
╠══════════════════════════════════════════════════════════════╣
║  Signal ID:   a1b2c3d4-e5f6-7890-abcd-ef1234567890         ║
║  Timestamp:   2026-03-04 08:00:00 UTC                       ║
║  Strategy:    Strategy A (Trend Following)                  ║
║  Regime:      TRENDING_BULL                                 ║
╠══════════════════════════════════════════════════════════════╣
║  Direction:   LONG                                          ║
║  Entry:       1.08234                                       ║
║  Stop Loss:   1.07934  (-30.0 pips)                         ║
║  Take Profit: 1.08834  (+60.0 pips)                         ║
║  R:R Ratio:   2.00                                          ║
╠══════════════════════════════════════════════════════════════╣
║  Position Size:  15,000 units  (1.12% of capital)           ║
║  Confidence:     0.72                                       ║
║  Expected Value: +$84.00                                    ║
╠══════════════════════════════════════════════════════════════╣
║  Component Scores:                                          ║
║    Technical:    0.78  ████████░░                            ║
║    Macro:        0.65  ███████░░░                            ║
║    Sentiment:    0.70  ███████░░░                            ║
║    Cross-Asset:  0.68  ███████░░░                            ║
║    Meta-Label:   0.74  ███████░░░                            ║
║    LLM Adjust:  +0.08                                       ║
╠══════════════════════════════════════════════════════════════╣
║  Risk Checks:                                               ║
║    [PASS] Position size <= 1.5% capital                     ║
║    [PASS] Drawdown within limits                            ║
║    [PASS] CPPI floor respected                              ║
║    [PASS] Daily loss limit OK                               ║
╠══════════════════════════════════════════════════════════════╣
║  Status:      PRESENTED                                     ║
║  Expires:     2026-03-04 12:00:00 UTC                       ║
╠══════════════════════════════════════════════════════════════╣
║  Actions:                                                   ║
║    apex signal approve a1b2c3d4                              ║
║    apex signal reject a1b2c3d4 --reason "..."                ║
║    apex signal modify a1b2c3d4 --sl 1.07900 --tp 1.09000    ║
╚══════════════════════════════════════════════════════════════╝
```

---

### `apex signal approve <id>`

Approve a signal for execution. The Execution Agent will immediately place the order on OANDA.

| Argument | Type | Required | Description |
|----------|------|----------|-------------|
| `id` | string | yes | Signal UUID (short prefix accepted) |

**Behavior**:
1. Validate signal exists and status is `PRESENTED`.
2. Re-check risk constraints (position size, drawdown, CPPI) at approval time.
3. If risk checks pass: set status to `APPROVED`, trigger execution.
4. If risk checks fail: display failure reason, do NOT execute.
5. On successful execution: display fill price, slippage, and trade ID.

**Output**:

```
Signal a1b2c3d4 approved.
Executing LONG 15,000 units EUR/USD...
Filled at 1.08237 (slippage: +0.3 pips)
Trade ID: 12345
SL: 1.07934 | TP: 1.08834
```

---

### `apex signal reject <id>`

Reject a signal. It will not be executed.

| Argument/Option | Type | Required | Description |
|-----------------|------|----------|-------------|
| `id` | string | yes | Signal UUID |
| `--reason` | string | yes | Rejection reason (stored for analysis) |

**Output**:

```
Signal a1b2c3d4 rejected.
Reason: "Upcoming FOMC decision, prefer to wait."
```

---

### `apex signal modify <id>`

Modify a signal's SL and/or TP, then approve it for execution.

| Argument/Option | Type | Required | Description |
|-----------------|------|----------|-------------|
| `id` | string | yes | Signal UUID |
| `--sl` | decimal | no | New stop loss price (5 decimal places) |
| `--tp` | decimal | no | New take profit price (5 decimal places) |

At least one of `--sl` or `--tp` MUST be provided.

**Behavior**:
1. Validate the new SL/TP values are logical (SL below entry for LONG, above for SHORT; TP above entry for LONG, below for SHORT).
2. Recalculate risk-reward ratio and expected value.
3. Re-run position sizing Layer 6 (hard cap check) with new SL distance.
4. Set status to `MODIFIED`, then trigger execution.

**Output**:

```
Signal a1b2c3d4 modified.
  SL: 1.07934 → 1.07900 (-33.4 pips)
  TP: 1.08834 → 1.09000 (+76.6 pips)
  R:R: 2.00 → 2.29
Executing LONG 15,000 units EUR/USD...
Filled at 1.08237 (slippage: +0.3 pips)
Trade ID: 12345
```

---

### `apex trade list`

List trades (open and/or closed).

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--state` | choice | `open` | `open`, `closed`, `all` |
| `--limit` | integer | 20 | Maximum number of trades to display |
| `--json` | flag | `false` | Output as JSON array |

**Default output**:

```
 Trade ID | Signal   | Direction | Entry   | Current | P&L      | Status
──────────┼──────────┼───────────┼─────────┼─────────┼──────────┼────────
 12345    | a1b2c3d4 | LONG      | 1.08237 | 1.08350 | +$16.95  | OPEN
 12340    | e5f6g7h8 | SHORT     | 1.08567 | 1.08234 | +$49.95  | CLOSED
```

---

### `apex trade show <id>`

Display full trade details.

| Argument | Type | Required | Description |
|----------|------|----------|-------------|
| `id` | string | yes | OANDA trade ID |

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--json` | flag | `false` | Output as JSON object |

**Output**:

```
Trade #12345
  Signal:       a1b2c3d4
  Direction:    LONG
  Units:        15,000
  Entry Price:  1.08237
  Current:      1.08350
  Stop Loss:    1.07934
  Take Profit:  1.08834
  Unrealized:   +$16.95
  Opened:       2026-03-04 08:00:15 UTC
  Duration:     2h 15m
```

---

### `apex trade close <id>`

Manually close an open trade.

| Argument/Option | Type | Required | Description |
|-----------------|------|----------|-------------|
| `id` | string | yes | OANDA trade ID |
| `--units` | integer | no | Partial close (omit for full close) |

**Behavior**:
1. Confirm the trade exists and is open.
2. Prompt user for confirmation: `Close trade #12345 (LONG 15,000 EUR/USD)? [y/N]`
3. On confirmation: send close request to OANDA.
4. Display result.

**Output**:

```
Trade #12345 closed.
  Direction:  LONG
  Entry:      1.08237
  Exit:       1.08350
  P&L:        +$16.95
  Duration:   2h 15m
```

---

### `apex status`

Display current portfolio status and risk metrics.

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--json` | flag | `false` | Output as JSON object |

**Output**:

```
APEX Portfolio Status
═══════════════════════════════════════
  Account Balance:    $100,250.00
  Net Asset Value:    $100,266.95
  Unrealized P&L:     +$16.95
  Today's P&L:        +$66.95

  Open Trades:        1
  Capital at Risk:    1.12%

  Drawdown:
    Current:          0.00%
    Max (session):    1.23%
    Max (all-time):   3.45%

  CPPI State:
    Floor:            $95,000.00
    Cushion:          $5,266.95
    Multiplier:       3.0
    Max Exposure:     $15,800.85

  Risk Metrics:
    Win Rate:         62.5% (25/40)
    Avg R:R:          1.85
    Profit Factor:    1.92
    Sharpe (annualized): 1.45
    Max Consec. Losses:  3
═══════════════════════════════════════
```

---

### `apex backtest run`

Run a backtest for one or more strategies.

| Option | Type | Required | Description |
|--------|------|----------|-------------|
| `--strategy` | choice | yes | `A`, `B`, `C`, or `all` |
| `--from` | date | no | Start date (YYYY-MM-DD), default: 2 years ago |
| `--to` | date | no | End date (YYYY-MM-DD), default: today |
| `--json` | flag | no | Output as JSON object |

**Output**: Summary statistics per strategy including total return, Sharpe ratio, max drawdown, win rate, profit factor, number of trades, and equity curve path (saved as PNG).

---

### `apex backtest validate`

Run statistical validation suite on backtest results.

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--json` | flag | `false` | Output as JSON object |

**Validation tests**:

| Test | Description | Pass Criterion |
|------|-------------|----------------|
| DSR (Deflated Sharpe Ratio) | Adjusts Sharpe for multiple testing | DSR > 0.95 |
| PBO (Probability of Backtest Overfitting) | CSCV method | PBO < 0.40 |
| MC (Monte Carlo) | 10,000 permutations of trade sequence | 95th percentile max drawdown < 15% |

**Output**:

```
APEX Backtest Validation
═══════════════════════════════════════
  Deflated Sharpe Ratio:         1.12 [PASS]
  Prob. Backtest Overfitting:    0.28 [PASS]
  Monte Carlo Max DD (95th):    11.2% [PASS]

  Overall: PASS (3/3)
═══════════════════════════════════════
```

---

## Output Format Contract

All commands support two output modes:

| Mode | Flag | Format |
|------|------|--------|
| Human-readable | (default) | Rich terminal output using `rich` library: tables, panels, progress bars |
| Machine-readable | `--json` | JSON to stdout, errors to stderr, exit code indicates success/failure |

When `--json` is provided:
- stdout contains ONLY valid JSON (no progress bars, no decorations).
- Errors are written to stderr as JSON: `{"error": "message", "code": "ERROR_CODE"}`.
- Exit code 0 for success, non-zero for failure.

## Global Options

These options are available on all commands:

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--verbose` / `-v` | flag | `false` | Enable debug logging to stderr |
| `--config` | path | `~/.apex/config.toml` | Path to configuration file |

## Dependencies

- `click` for CLI framework
- `rich` for terminal formatting (tables, panels, progress indicators)
- `src/interfaces/cli.py` — `CLIPort` protocol
