# Phase 0 Research: APEX Multi-Agent EUR/USD Trading Platform

**Branch**: `003-revamp-platform` | **Date**: 2026-03-04 | **Status**: Complete
**Input**: [spec.md](./spec.md), [plan.md](./plan.md), prior research (see [References](#5-prior-research-references))

---

## 1. Overview

All technical unknowns for this implementation were resolved during prior research phases:

- **First extreme evaluation** (`docs/research/extreme-evaluation.md`) — Identified 11 fundamental problems in APEX v1 and produced the portfolio architecture (v2).
- **Second extreme evaluation** (`docs/research/second-evaluation.md`) — Simplified signals (12 conditions to 4), introduced CPPI drawdown, cross-asset signals, gold-standard backtesting. Produced v3.
- **Architecture Decision Records** (`docs/research/architecture-decisions.md`) — 23 ADRs covering every technical and strategic choice.
- **Strategy validation** (`docs/research/strategy-validation.md`) — Evidence base for each strategy.
- **PRD v3.0** (`specs/prd.md`) — Full specification incorporating all v3 changes.

**Result: Zero "NEEDS CLARIFICATION" items remain.** This document consolidates resolved decisions and dependency best practices for implementation reference.

---

## 2. Dependency Best Practices

### 2.1 `oandapyV20` — OANDA v20 API

- **Rate limits**: 30 requests/second for practice accounts. Batch candle requests where possible (max 5000 candles per request for H1/H4).
- **Practice vs live isolation**: Use `practice=True` in account configuration. Practice and live use different hostnames (`api-fxpractice.oanda.com` vs `api-fxtrade.oanda.com`). Never share configuration between environments.
- **Order types for SL/TP**: Use `STOP_LOSS` and `TAKE_PROFIT` on the trade itself (dependent orders), not standalone orders. This guarantees atomic SL/TP attachment. For trailing stops, use `TRAILING_STOP_LOSS` with `distance` in price units (not pips).
- **Streaming vs polling**: Use polling on 4H candle close (APScheduler). Streaming is unnecessary for swing trading timeframes and adds connection management complexity.
- **Error handling**: OANDA returns HTTP 429 on rate limit. Implement exponential backoff starting at 1s, max 60s. For order rejection (insufficient margin, invalid price), log and alert — do not retry automatically.

### 2.2 `hmmlearn` — Online HMM Implementation

- **Approach**: Cappe (2009) online EM algorithm. The `hmmlearn` library only supports batch fitting (`GaussianHMM.fit()`). Implement online EM as a wrapper that:
  1. Initializes parameters from a small batch (first 252 trading days).
  2. Updates parameters incrementally using sufficient statistics with a decay factor (step size `eta_t = 1/t^alpha`, alpha in [0.5, 1.0]).
  3. Never refits on full history — this prevents look-ahead bias.
- **State count**: 2 states (calm/turbulent). 3 states showed marginal improvement (Ayodeji 2016) but adds complexity.
- **Input features**: Daily log returns + realized volatility (21-day rolling). Normalize before fitting.
- **Role**: Secondary confirmation only. ADX+DI+BB Width is the primary regime detector (ADR-019). HMM agrees with ADX = high confidence. HMM contradicts = reduce position size 30%.

### 2.3 `transformers` (FOMC-RoBERTa) — CB Statement Classification

- **Model**: `gtfintechlab/FOMC-RoBERTa` from Hugging Face.
- **Loading**: Load once at startup with `pipeline("text-classification", model="gtfintechlab/FOMC-RoBERTa")`. Cache the model in `~/.cache/huggingface/` (default behavior). First load downloads ~500MB; subsequent loads are instant from cache.
- **Per-sentence classification**: Split CB statements into sentences. Classify each sentence individually. Aggregate with confidence-weighted scoring: `net_score = (hawk_score - dove_score) / total`. This is more accurate than classifying the full text as one block.
- **Track deltas, not absolutes**: The signal is the *change* in tone vs the previous meeting (Hansen & McMahon 2016), not the absolute score. A shift from -0.3 (dovish) to 0.0 (neutral) is a hawkish surprise.
- **Latency**: ~10-30ms per sentence on CPU. Full statement (~20-40 sentences) processes in < 1s.

### 2.4 `faiss-cpu` — Vector Similarity Search

- **Index type**: `IndexFlatIP` (flat inner product / cosine similarity) for < 100K vectors. No need for IVF or HNSW at our scale (~5K-10K event embeddings over 15 years of data).
- **Persistence**: Serialize index with `faiss.write_index()` / `faiss.read_index()` to a binary file. Reload at startup. Persist after each new event embedding is added.
- **Thread safety**: FAISS read operations are thread-safe. Write operations (add vectors) are NOT. Use a mutex or queue writes to a single thread. In practice, we add vectors infrequently (after events), so a simple lock suffices.
- **Embedding model**: Fin-E5 (`sentence-transformers`) for financial-specific embeddings. Dimension: 768. Normalize vectors before adding to `IndexFlatIP` for cosine similarity.

### 2.5 `scikit-learn` (RandomForest) — Meta-Labeling

- **Triple-barrier labeling** (Lopez de Prado, AFML ch. 3): For each trade entry, define 3 barriers — upper (TP at 4x ATR), lower (SL at 2x ATR), vertical (time stop at 5 days). Label = which barrier is hit first. This produces labels: +1 (TP hit), -1 (SL hit), 0 (time stop). The RF predicts P(+1).
- **Features**: 1H RSI, 1H BB position, 1H MACD histogram, time-of-day, VRP z-score, volume delta.
- **SHAP integration**: After training, run `shap.TreeExplainer(rf_model)` on test data. Remove features with mean |SHAP| < 0.01. This is mandatory — it prevents feature bloat and overfitting.
- **Walk-forward training**: Retrain RF on each walk-forward in-sample window. Never use future data. Use `class_weight='balanced'` since labels may be imbalanced.

### 2.6 `LangGraph` — Workflow Orchestration

- **Pattern**: Classification-first, no debate. The workflow is:
  1. Receive event/data → 2. Classify with local models (FOMC-RoBERTa, FinBERT) → 3. If low confidence, run self-consistency (3x with temperature 0.3) → 4. Compute confidence modulation (max +/-15%) → 5. Return structured result.
- **No debate nodes**: ADR-020 eliminated the bull/bear/judge debate pattern. Self-consistency (same classification repeated 3-5 times, check agreement >= 60%) replaces it. Cheaper, faster, more reliable.
- **Checkpointing**: Use `PostgresSaver` for state persistence. Every graph invocation is checkpointed to PostgreSQL. This provides full audit trail and crash recovery.
- **Graph structure**: Keep the graph simple — sequential nodes with one conditional branch (confidence check). Avoid deeply nested subgraphs.

### 2.7 `SQLAlchemy 2.x` — Database Layer

- **Async decision**: Use synchronous SQLAlchemy. The system is single-user, single-pair, with < 10 DB operations per analysis cycle. Async adds complexity (async sessions, event loop management) with zero benefit at this scale.
- **Migration strategy**: Alembic with `--autogenerate`. Run migrations in CI. Keep models in `src/data/models.py` as single source of truth.
- **Session management**: Use `sessionmaker` with `expire_on_commit=False`. Create a new session per analysis cycle (context manager pattern). No long-lived sessions. No global session.
- **Schema**: PostgreSQL 16+. Standard relational schema — no TimescaleDB extensions needed for < 100K rows (ADR-006).

### 2.8 `click` — CLI Interface

- **Design**: Hierarchical command groups: `apex run`, `apex signal`, `apex trade`, `apex backtest`, `apex status`.
- **Signal approval workflow**: `apex signal list` shows pending signals. `apex signal approve <id>` executes. `apex signal reject <id> --reason "..."` logs rejection. Simple, scriptable, no frontend needed.
- **Formatting**: Use `click.echo()` with rich-text tables for signal cards. Include all component scores, regime, risk check results. Color-code confidence (green > 0.7, yellow 0.5-0.7, red < 0.5).
- **Why CLI**: Fastest path to MVP. No frontend complexity. Satisfies the semi-automatic human-in-the-loop requirement. Future upgrade to web/Telegram is additive, not replacement (Clarification Q1).

---

## 3. Integration Patterns

### 3.1 OANDA API Failure Handling

```
On API failure (timeout, 5xx, rate limit):
1. Log error with full context (endpoint, params, HTTP status, body).
2. Wait 60 seconds.
3. Retry (same request).
4. Repeat up to 5 attempts total.
5. After 5 failures: mark signal as EXPIRED, log alert, continue to next cycle.

Order-specific:
- On order rejection (400): Do NOT retry. Log rejection reason. Mark signal REJECTED.
- On insufficient margin: Log alert. Do not retry.
- On price slippage > 5 pips from signal: Log warning but execute (market orders).
```

Queue behavior: Failed signals enter a retry queue checked at the start of each 4H cycle. Signals older than 12 hours are automatically expired (market conditions have changed).

### 3.2 Dukascopy Historical Data Import

- **Source**: Dukascopy free tick data download (`dukascopy.com/swiss/english/marketwatch/historical/`).
- **Format**: Binary `.bi5` files (LZMA compressed), one file per hour per instrument.
- **Aggregation pipeline**:
  1. Download tick data for EUR/USD 2010-2025.
  2. Decompress `.bi5` → tick-level DataFrame (timestamp, ask, bid, ask_volume, bid_volume).
  3. Aggregate to H1, H4, D candles using bid midpoint: `mid = (ask + bid) / 2`.
  4. Validate: no gaps > 4 hours (excluding weekends). Flag any gaps for manual review.
  5. Store aggregated candles in PostgreSQL `candles` table with `source='dukascopy'`.
- **One-time process**: Run once during data setup. Not part of the live trading loop (live uses OANDA).

### 3.3 ALFRED Vintage Data Loading

- **Purpose**: Point-in-time correctness for backtesting. FRED provides the *latest revised* value; ALFRED provides what was *actually available* on any given date.
- **API**: Same endpoint as FRED (`api.stlouisfed.org`) with `realtime_start` and `realtime_end` parameters.
- **Pattern**:
  1. For each macro indicator (GDP, CPI, NFP, etc.), request all vintages for 2010-2025.
  2. For each backtest date, look up the vintage that was available on that date (the most recent vintage with `realtime_start <= date`).
  3. Store vintages in a `macro_vintages` table with columns: `series_id`, `date`, `vintage_date`, `value`.
- **Critical for**: GDP (revised 3+ times over 2 years), employment numbers (monthly revisions), CPI (annual benchmark revisions).

### 3.4 APScheduler Job Design

**Scheduled jobs (4H cycle)**:
1. `ingest_data` — Fetch latest candles, macro data, news. Runs at H4 candle close (00:00, 04:00, 08:00, 12:00, 16:00, 20:00 UTC).
2. `generate_signals` — Run regime detection, strategy evaluation, risk sizing. Triggered after `ingest_data` completes.
3. `check_open_trades` — Update trailing stops, check time stops, verify SL/TP status. Runs every 1H.
4. `retry_failed` — Process retry queue for failed API calls. Runs at start of each 4H cycle.

**Event-driven triggers**:
1. `on_macro_release` — Triggered by Finnhub calendar webhook or polling (every 5 min during event windows). When |surprise| > threshold, triggers Strategy C pipeline.
2. `on_trade_close` — Triggered when a trade hits SL/TP/time stop. Initiates reflection cycle.

**Implementation**: Use `APScheduler` `BackgroundScheduler` with `CronTrigger` for scheduled jobs. Event-driven triggers use `IntervalTrigger` (5-min poll) during pre-defined event windows.

---

## 4. Resolved Decisions Summary Table

| Topic | Decision | Rationale | Reference |
|-------|----------|-----------|-----------|
| Primary signal | Donchian(20) breakout | 1 parameter, structural, 100+ years evidence (Hurst/Ooi/Pedersen 2017) | ADR-018 |
| Regime detection | ADX+DI+BB Width primary, Online HMM secondary | Deterministic, no training, no look-ahead bias | ADR-019 |
| LLM pattern | Classification + self-consistency | 80% cheaper, faster, more reliable than debate | ADR-020 |
| Drawdown control | CPPI graduated (25% at 3%, 50% at 5%, 75% at 10%, halt at 15%) | Smooth deleverage, no cliff effect (Black & Perold 1992) | ADR-021 |
| Backtest data | Dukascopy (price) + ALFRED (macro) | No revision look-ahead bias | ADR-022 |
| Memory system | BM25 (text reflections) + FAISS (pattern vectors) hybrid | BM25 for lexical match, FAISS for semantic similarity | ADR-023 |
| UI channel | CLI via `click` | Fastest MVP path, no frontend complexity | Clarification Q1 |
| API failure handling | Queue + retry 60s intervals, max 5 attempts | Standard broker API resilience pattern | Clarification Q2 |
| Signal lifecycle | GENERATED -> PRESENTED -> APPROVED/REJECTED -> EXECUTED/EXPIRED | Complete audit trail, human-in-the-loop enforcement | Clarification Q3 |
| Availability model | Best-effort + DB checkpoint via PostgresSaver | No HA needed for paper trading; crash recovery via checkpoints | Clarification Q4 |
| Conflicting signals | Both execute independently | Portfolio-First principle (Constitution II); risk layer manages aggregate exposure | Clarification Q5 |
| Database | PostgreSQL 16+ (standard) | < 100K rows; TimescaleDB is overkill | ADR-006 |
| Framework | LangGraph | Audit trail via PostgresSaver, proven in trading (TradingAgents) | ADR-004 |
| Sentiment model | FinBERT local | Free, no rate limit, offline, ~100ms latency | ADR-017 |
| Async DB | No (synchronous SQLAlchemy) | Single user, < 10 ops/cycle; async adds complexity with zero benefit | Plan: Technical Context |

---

## 5. Prior Research References

| Document | Path | Content |
|----------|------|---------|
| First extreme evaluation | `docs/research/extreme-evaluation.md` | 11 fundamental problems in v1, portfolio architecture |
| Second extreme evaluation | `docs/research/second-evaluation.md` | Signal simplification, CPPI, cross-asset signals, backtesting methodology |
| Architecture Decision Records | `docs/research/architecture-decisions.md` | 23 ADRs (001-023) covering all technical decisions |
| Strategy validation | `docs/research/strategy-validation.md` | Evidence base for each strategy |
| PRD v3.0 | `specs/prd.md` | Full product specification with all v3 changes |
