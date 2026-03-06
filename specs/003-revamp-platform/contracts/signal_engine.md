# Contract: Signal Engine

> Defines the interface contract for the APEX signal generation pipeline, from data ingestion through to the final signal card presented to the user.

## Parties

| Producer | Consumer |
|----------|----------|
| Signal Engine pipeline (strategies, meta-labeling, LLM, position sizing) | CLI presentation layer, Execution Agent |

## Input: DataSnapshot

The signal engine receives a `DataSnapshot` object containing all market data and context needed for analysis. All fields MUST be populated before the pipeline begins.

```python
@dataclass
class DataSnapshot:
    # OHLCV data
    ohlcv_h1: list[OHLCVBar]    # Last 500 H1 candles
    ohlcv_h4: list[OHLCVBar]    # Last 500 H4 candles
    ohlcv_d: list[OHLCVBar]     # Last 500 daily candles

    # Technical indicators (pre-computed)
    indicators: IndicatorSet     # RSI, MACD, Bollinger, ATR, etc.

    # Macro context
    macro: MacroContext           # Interest rates, CPI, NFP, PMI

    # Sentiment data
    sentiment: SentimentData     # COT positioning, retail sentiment

    # Cross-asset correlations
    cross_asset: CrossAssetData  # DXY, US10Y, gold, S&P 500

    # Regime classification
    regime: RegimeState          # Current market regime

    # Timestamp
    timestamp: datetime          # Snapshot creation time (UTC)
```

## Output: Signal

The pipeline produces a `Signal` object with the following fields.

```python
@dataclass
class Signal:
    id: UUID
    timestamp: datetime
    direction: Literal["LONG", "SHORT"]
    entry_price: Decimal              # 5 decimal places
    stop_loss: Decimal                # 5 decimal places
    take_profit: Decimal              # 5 decimal places
    position_size_units: int          # Signed units for OANDA
    position_size_pct: Decimal        # Percentage of capital risked
    confidence: Decimal               # 0.00 - 1.00
    regime: str                       # e.g., "TRENDING_BULL", "RANGE_BOUND"
    status: SignalStatus              # Lifecycle state (see below)

    # Component scores (transparency layer)
    component_scores: ComponentScores

    # Metadata
    strategy_id: str                  # Which strategy produced the signal
    timeframe: str                    # Primary timeframe (e.g., "H4")
    risk_reward_ratio: Decimal        # TP distance / SL distance
    expected_value: Decimal           # confidence * reward - (1 - confidence) * risk
    expiry: datetime                  # Signal expires if not acted on
```

```python
@dataclass
class ComponentScores:
    technical: Decimal         # 0.00 - 1.00
    macro: Decimal             # 0.00 - 1.00
    sentiment: Decimal         # 0.00 - 1.00
    cross_asset: Decimal       # 0.00 - 1.00
    meta_label: Decimal        # 0.00 - 1.00 (probability of profit)
    llm_modulation: Decimal    # -0.15 to +0.15 (adjustment factor)
```

## Pipeline Flow

The signal generation pipeline executes the following stages in strict order:

```
DataSnapshot
    |
    v
[1] Regime Detection
    |   Classifies market into regime (trending/ranging/volatile/quiet)
    |   Output: RegimeState
    v
[2] Strategy Selection
    |   Selects active strategies based on regime
    |   Trending → Strategy A (trend-following)
    |   Ranging  → Strategy B (mean-reversion)
    |   Any      → Strategy C (breakout)
    v
[3] Signal Generation
    |   Each selected strategy produces candidate signals
    |   Output: list[CandidateSignal]
    v
[4] Meta-Labeling Filter
    |   Binary classifier predicts probability of profit for each candidate
    |   Filters out candidates with meta_label < 0.50
    |   Output: list[FilteredSignal]
    v
[5] LLM Confidence Modulation
    |   LLM reviews signal context via LangGraph orchestration
    |   Applies adjustment: confidence = base_confidence + llm_adjustment
    |   Constraint: |llm_adjustment| <= 0.15
    |   Constraint: LLM NEVER inverts signal direction
    |   Uses 3-run self-consistency voting (≥60% agreement required)
    |   Output: list[ModulatedSignal]
    v
[6] 6-Layer Position Sizing
    |   Layer 1: Strategy volatility target (A=4%, B=3%, C=3%)
    |   Layer 2: Equal Risk Contribution (risk parity across strategies)
    |   Layer 3: Portfolio volatility target (10% annualized)
    |   Layer 4: Dynamic fractional Kelly (0.25-0.50 based on trailing edge)
    |   Layer 5: CPPI graduated drawdown (25%@3%, 50%@5%, 75%@10%, halt@15%)
    |   Layer 6: Correlation circuit breaker (pairwise>0.70→-30%, 1stPC>50%→-40%)
    |   Hard cap: 1.5% of capital applied after all layers
    |   Carry overlay: ±20% adjustment based on rate differential
    |   Output: final position_size_units, position_size_pct
    v
Signal Card
    |   Assembled Signal object with all fields populated
    |   status = GENERATED
    v
Present to User via CLI
```

## Trigger Conditions

| Trigger Type | Condition | Behavior |
|-------------|-----------|----------|
| Scheduled | Every 4 hours at candle close (00:00, 04:00, 08:00, 12:00, 16:00, 20:00 UTC) | Full pipeline execution |
| Event-driven | High-impact economic event released | Pipeline executes 5 minutes after release time |

The scheduler MUST NOT trigger during weekends (Friday 22:00 UTC to Sunday 22:00 UTC) when the forex market is closed.

## Signal Status Lifecycle

```
GENERATED ──→ PRESENTED ──→ APPROVED ──→ EXECUTED
                  │              │
                  ├──→ REJECTED  │
                  │              │
                  ├──→ MODIFIED ─┘
                  │
                  └──→ EXPIRED (after expiry timestamp)
```

| Status | Description |
|--------|-------------|
| `GENERATED` | Pipeline produced the signal |
| `PRESENTED` | Signal card displayed to user in CLI |
| `APPROVED` | User approved signal for execution |
| `REJECTED` | User rejected signal (reason stored) |
| `MODIFIED` | User modified SL/TP then approved |
| `EXECUTED` | Order placed on OANDA and filled |
| `EXPIRED` | Signal passed its expiry without user action, or OANDA order failed after max retries |

## Constraints

### LLM Modulation Rules

1. The LLM adjustment MUST be in the range `[-0.15, +0.15]`.
2. The LLM MUST NOT invert the signal direction. If the deterministic pipeline says LONG, the LLM cannot change it to SHORT.
3. Self-consistency: The LLM is queried 3 times with the same prompt (temperature=0.3). The majority label is used. At least 2 of 3 must agree (≥60% agreement).
4. If self-consistency fails (<60% agreement), the LLM adjustment is set to `0.00`.

### Position Sizing Rules

1. Every signal MUST pass through all 6 layers sequentially. No layer can be skipped.
2. Each layer can only reduce or maintain the position size, never increase it beyond the previous layer's output (except Layer 1 which sets the initial size).
3. The final position size MUST NOT exceed 1.5% of current capital at risk.
4. If position size rounds to 0 units, the signal is discarded (not presented to user).

### Determinism Requirement

Given identical `DataSnapshot` input:
- Stages 1-4 (Regime Detection through Meta-Labeling) MUST produce **identical** output every time.
- Stage 5 (LLM Modulation) has **controlled variance** via 3-run self-consistency voting. The majority label provides stability, but exact values may vary across runs.
- Stage 6 (Position Sizing) is deterministic given its inputs.

For backtesting, LLM modulation is replaced with a fixed historical adjustment or set to `0.00`.

## Dependencies

- `src/interfaces/signal.py` — `SignalPort` protocol
- `src/interfaces/strategy.py` — `StrategyPort` protocol
- LangGraph for LLM orchestration (Stage 5)
- scikit-learn or equivalent for meta-labeling model (Stage 4)
