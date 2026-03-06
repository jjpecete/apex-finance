# Tasks: APEX Multi-Agent EUR/USD Trading Platform

**Input**: Design documents from `/specs/003-revamp-platform/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/
**Tests**: REQUIRED — Constitution Principle III mandates TDD (NON-NEGOTIABLE). Red-Green-Refactor enforced.

**Organization**: Tasks grouped by user story for independent implementation and testing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2)
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization, packaging, and tooling

- [X] T001 Create project directory structure per plan.md (all src/ subdirectories, tests/, config/, alembic/)
- [X] T002 Initialize Python project with pyproject.toml — Python 3.12+, all dependencies (LangGraph, SQLAlchemy, oandapyV20, pandas-ta, hmmlearn, scikit-learn, shap, transformers, sentence-transformers, faiss-cpu, rank-bm25, APScheduler, click, rich), dev dependencies (pytest, pytest-cov, ruff, mypy)
- [X] T003 [P] Configure ruff (linting + formatting) and mypy (strict mode) in pyproject.toml
- [X] T004 [P] Create config/logging.yaml with structured JSON logging (DEBUG=calculations, INFO=signals/trades, WARNING=risk, ERROR=failures)
- [X] T005 [P] Create .env.example with all required environment variables (OANDA_API_KEY, OANDA_ACCOUNT_ID, DATABASE_URL, FRED_API_KEY, FINNHUB_API_KEY, NASDAQ_DATA_LINK_API_KEY, MYFXBOOK_EMAIL, MYFXBOOK_PASSWORD, CFTC_APP_TOKEN)
- [X] T006 [P] Create .gitignore (include .env, .venv, __pycache__, *.pyc, .mypy_cache, .ruff_cache, models/)
- [X] T007 [P] Create config/docker-compose.yaml with PostgreSQL 16 service
- [X] T008 Create src/config/settings.py — Pydantic BaseSettings loading from YAML + .env, with validation

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

### Database & ORM

- [X] T009 Initialize Alembic in alembic/ directory with SQLAlchemy 2.x async-compatible env.py
- [X] T010 Create src/data/models.py — All 17 SQLAlchemy ORM models per data-model.md (OHLCV, TechnicalIndicators, MacroIndicators, EconomicEvents, COTReports, RetailSentiment, NewsArticles, CrossAssetPrices, CMEFutures, RegimeStates, VarianceRiskPremium, MonthEndFlows, EMFXStress, Signal, AgentReasoning, Trade, Reflection)
- [X] T011 Create Alembic migration for initial schema (all 17 tables with indexes and constraints) in alembic/versions/
- [X] T012 Create src/data/repository.py — Database access layer with session-per-cycle pattern (get_session context manager, CRUD operations for all entities)

### Interfaces (Python Protocols)

- [X] T013 [P] Create src/interfaces/data.py — DataProvider, IndicatorCalculator protocols per signal_engine.md contract
- [X] T014 [P] Create src/interfaces/signals.py — RegimeDetector, SignalGenerator protocols
- [X] T015 [P] Create src/interfaces/strategies.py — Strategy protocol (generate_signal, get_name, get_regime_filter)
- [X] T016 [P] Create src/interfaces/risk.py — PositionSizer, RiskManager, PortfolioState protocols
- [X] T017 [P] Create src/interfaces/llm.py — CBClassifier, SentimentAnalyzer, SimilarityFinder protocols
- [X] T018 [P] Create src/interfaces/execution.py — OrderExecutor, TradeTracker protocols per oanda_client.md contract
- [X] T019 [P] Create src/interfaces/backtest.py — BacktestRunner, StatisticalValidator protocols

### Configuration

- [X] T020 [P] Create config/default.yaml — All strategy parameters with academic source comments (donchian_period: 20, adx_threshold: 25, cppi_levels, vol_targets, kelly_fractions, ewma_lambda: 0.94, carry_overlay_range: [0.80, 1.20], max_concurrent_trades: 3, min_rr_ratios: {A: 2.0, B: 1.5, C: 2.0}, event_thresholds: {tier1: 0.75, tier2: 1.0}, trust_weights_initial: {technical: 0.25, macro: 0.35, cross_asset: 0.20, sentiment: 0.20}, etc.)
- [X] T021 [P] Create config/strategies/strategy_a.yaml, strategy_b.yaml, strategy_c.yaml — Per-strategy parameters
- [X] T022 Create tests/conftest.py — Shared fixtures (db_session, sample_ohlcv_data, sample_signal, mock_oanda_response)

### Logging & Error Handling

- [X] T023 Create src/config/logging_setup.py — Configure structlog/logging with JSON formatter, log levels per constitution Principle VII

**Checkpoint**: Foundation ready — user story implementation can now begin

---

## Phase 3: User Story 1 — Receive Actionable Trade Signal (Priority: P1) 🎯 MVP

**Goal**: Ingest data, detect regime, generate signals from 3 strategies, calculate position size, present signal card via CLI

**Independent Test**: Run a scheduled analysis cycle with historical data fixture and verify a signal card is produced with all required fields (direction, entry, SL, TP, position size, confidence, regime, component scores)

### Tests for US1 (TDD — Write FIRST, verify they FAIL)

- [X] T024 [P] [US1] Write tests for deterministic indicator calculations in tests/unit/test_indicators.py — Donchian(20), ADX(14), DI+/DI-, BB(20,2), RSI(14), MACD(12,26,9), ATR(14), Stochastic(14,3,3) with known input/output pairs
- [X] T025 [P] [US1] Write tests for ADX+DI+BB Width regime detector in tests/unit/test_regime.py — TRENDING (ADX>25), RANGING (ADX<20, BB<30%), VOLATILE (ADX>25, BB>70%), UNCERTAIN cases
- [X] T026 [P] [US1] Write tests for Strategy A (trend-following) in tests/unit/test_strategies.py — 4 conditions: regime=TRENDING, Donchian breakout, macro alignment, COT not contrarian
- [X] T027 [P] [US1] Write tests for Strategy B (mean-reversion) in tests/unit/test_strategies.py — RANGING regime, BB touch, RSI extreme, macro direction filter
- [X] T028 [P] [US1] Write tests for economic surprise calculator in tests/unit/test_surprise.py — (actual - forecast) / historical_std_dev, threshold checks
- [X] T029 [P] [US1] Write tests for Strategy C (event-driven) in tests/unit/test_strategies.py — surprise threshold, 5min-3h window, asymmetric sizing for negative surprises
- [X] T030 [P] [US1] Write integration test for OANDA client in tests/integration/test_oanda_client.py — Use recorded fixture for candle data, mock HTTP responses
- [X] T031 [P] [US1] Write integration test for FRED/ALFRED client in tests/integration/test_fred_client.py — Recorded fixture for macro data
- [X] T032 [P] [US1] Write integration test for signal pipeline in tests/integration/test_signal_pipeline.py — End-to-end: data → regime → strategy → signal with historical data snapshot

### Implementation for US1

#### Data Ingestion (Data Agent domain)

- [X] T033 [P] [US1] Implement src/clients/oanda.py — OANDA v20 client: fetch EUR/USD candles (H1, H4, D), account summary, rate limiting (100 req/s), retry logic per oanda_client.md contract
- [X] T034 [P] [US1] Implement src/clients/fred.py — FRED/ALFRED API client: fetch macro indicators (fed_funds_rate, ecb_deposit_rate, cpi, gdp, nfp), support vintage dates for ALFRED
- [X] T035 [P] [US1] Implement src/clients/finnhub.py — Finnhub client: economic calendar (events with actual/forecast/previous), news headlines
- [X] T036 [US1] Implement src/data/indicators.py — Deterministic technical indicator calculations using pandas-ta: Donchian(20), ADX(14), DI+/DI-, BB(20,2), RSI(14), MACD(12,26,9), ATR(14), Stochastic(14,3,3). Same input MUST always produce same output (FR-002)
- [X] T037 [US1] Implement src/data/surprise.py — Economic surprise calculator: standardized_surprise = (actual - forecast) / rolling_std_dev. Per event type normalization.

#### Regime Detection (Signal Agent domain)

- [X] T038 [US1] Implement src/regime/adx_detector.py — Primary regime detector: ADX+DI+BB Width per detect_regime() spec. Returns (regime, confidence) tuple. Deterministic, no training (FR-003)
- [X] T039 [US1] Implement src/regime/hmm_detector.py — Secondary: Online HMM (Cappe 2009 online EM). 2-state model, initialized from 252-day batch, incremental updates. Never introduces look-ahead bias (FR-004)

#### Strategy Engines (Strategy Agent domain)

- [X] T040 [US1] Implement src/strategies/base.py — Base strategy class implementing Strategy protocol. Common: entry_price, stop_loss (2x ATR), take_profit (4x ATR), signal strength calculation
- [X] T041 [US1] Implement src/strategies/trend_following.py — Strategy A: 4 conditions (regime=TRENDING, Donchian(20) breakout, macro_score alignment, COT not contrarian). Returns direction + strength. Exit rules: SL 2xATR, TP 4xATR, time stop 5 days, trailing stop at 1xATR after 2xATR profit. Min R:R 1:2 (FR-005, FR-027)
- [X] T042 [US1] Implement src/strategies/mean_reversion.py — Strategy B: RANGING regime + BB touch + RSI extreme (<30 or >70) + Stochastic confirmation + macro direction filter. Exit rules: SL 1xATR(4H), TP BB middle, time stop 2 days, regime-change stop (close immediately if regime transitions to TRENDING/VOLATILE). Min R:R 1:1.5 (FR-007, FR-027)
- [X] T043 [US1] Implement src/strategies/event_driven.py — Strategy C: |surprise| > tier threshold (Tier 1: 0.75 SD for FOMC/NFP/ECB; Tier 2: 1.0 SD for CPI/PMI) within 5min-3h window, asymmetric sizing +20% for negative surprises. Exit rules: SL 1.5xATR(1H), TP 3xATR(1H) or session close, time stop 3h, regime override (tighten to 1xATR if VOLATILE). Min R:R 1:2 (FR-008, FR-022, FR-027, FR-029)

#### Signal Generation & Presentation

- [X] T044 [US1] Implement src/signals/generator.py — Signal generation orchestrator: selects strategy based on regime + trigger type, assembles DataSnapshot, generates Signal with all component scores, persists to DB (FR-013)
- [X] T045 [US1] Implement src/cli/formatters.py — Signal card and trade card rich terminal formatters: direction, entry/SL/TP, position size, confidence bar, regime badge, component scores, risk check results
- [X] T046 [US1] Implement src/cli/app.py — Click CLI entry point with group structure per cli_interface.md contract
- [X] T047 [US1] Implement src/cli/commands/signal.py — `apex signal list`, `apex signal show <id>` commands
- [X] T048 [US1] Implement src/cli/commands/run.py — `apex run --once` (single analysis cycle) and `apex run` (scheduler start)
- [X] T049 [US1] Implement src/scheduler/jobs.py — APScheduler: 4H scheduled trigger at candle close times (00:00, 04:00, 08:00, 12:00, 16:00, 20:00 UTC), event-driven trigger via Finnhub calendar polling (FR-024)

#### Missing Data Clients (Data Agent domain — PRD coverage)

- [X] T109 [P] [US1] Implement src/clients/ecb.py — ECB SDW API client: fetch deposit rate, main refinancing rate, HICP, 10Y/2Y yields, unemployment, GDP, EUR/USD reference rate. No auth required. Series IDs per PRD section 9.6
- [X] T110 [P] [US1] Implement src/clients/cot.py — CFTC COT report client via Socrata API: fetch Legacy (6dca-aqww) and TFF (gpe5-46if) reports for EURO FX (code 099741). Calculate net_speculative and net_spec_pct_52w. Weekly Friday data with 3-day lag
- [X] T111 [P] [US1] Implement src/clients/myfxbook.py — Myfxbook retail sentiment client: session-based auth (email/password → session_id), fetch EUR/USD long_pct/short_pct/total_positions. Rate limit: 100 req/day
- [X] T112 [P] [US1] Write integration tests for ECB/COT/Myfxbook clients in tests/integration/test_ecb_client.py, test_cot_client.py, test_myfxbook_client.py — Recorded fixtures, mock HTTP responses

**Checkpoint**: US1 complete — system ingests data, detects regime, generates signals from 3 strategies, displays signal card via CLI

---

## Phase 4: User Story 2 — Approve and Execute Trade via Paper Trading (Priority: P1)

**Goal**: User approves/rejects/modifies signals via CLI, system executes on OANDA practice account, tracks trade lifecycle

**Independent Test**: Approve a signal and verify the order appears on OANDA practice account with correct entry, SL, TP, and position size

### Tests for US2 (TDD)

- [X] T050 [P] [US2] Write tests for order manager in tests/unit/test_order_manager.py — Place order, retry on failure (60s × 5), mark signal EXPIRED after max retries
- [X] T051 [P] [US2] Write tests for trade tracker in tests/unit/test_trade_tracker.py — Track open trades, detect SL/TP/time stop hits, calculate P&L in pips and USD
- [X] T052 [P] [US2] Write integration test for execution pipeline in tests/integration/test_execution_pipeline.py — Signal approval → order placement → trade tracking with mock OANDA

### Implementation for US2

- [X] T053 [US2] Implement src/execution/order_manager.py — Order placement on OANDA practice: market orders with stopLossOnFill + takeProfitOnFill, retry logic (60s intervals, max 5 attempts), queue + alert on persistent failure (FR-012)
- [X] T054 [US2] Implement src/execution/trade_tracker.py — Trade lifecycle management: OPEN → SL_HIT/TP_HIT/TIME_STOP/MANUAL_CLOSE, poll OANDA for trade status, calculate P&L, update DB
- [X] T055 [US2] Implement src/cli/commands/signal.py (extend) — `apex signal approve <id>`, `apex signal reject <id> --reason "..."`, `apex signal modify <id> --sl --tp` (recalculates position size)
- [X] T056 [US2] Implement src/cli/commands/trade.py — `apex trade list`, `apex trade show <id>`, `apex trade close <id>`

**Checkpoint**: US2 complete — full signal→approve→execute→track loop works on OANDA paper trading

---

## Phase 5: User Story 3 — Portfolio Risk Management in Real Time (Priority: P1)

**Goal**: 6-layer position sizing, CPPI graduated drawdown, correlation circuit breaker, aggregate risk limits

**Independent Test**: Simulate drawdown scenarios and verify position sizes reduce per CPPI schedule; verify max 1.5% per trade cap never violated

### Tests for US3 (TDD)

- [X] T057 [P] [US3] Write tests for 6-layer position sizer in tests/unit/test_position_sizer.py — Each layer independently: vol target, risk parity, portfolio vol, Kelly, CPPI, correlation breaker. Known input/output pairs per second-evaluation.md code
- [X] T058 [P] [US3] Write tests for CPPI graduated drawdown in tests/unit/test_cppi.py — 0-3% → 1.0x, 3-5% → 0.75x, 5-10% → 0.50x, 10-15% → 0.25x, ≥15% → 0.0x (halt)
- [X] T059 [P] [US3] Write tests for correlation circuit breaker in tests/unit/test_correlation.py — Pairwise > 0.70 → reduce 30%, 1st PC > 50% → reduce 40%
- [X] T060 [P] [US3] Write test for aggregate risk limit in tests/unit/test_position_sizer.py — Verify position never exceeds 1.5% of capital, aggregate open risk ≤ 3%

### Implementation for US3

- [X] T061 [US3] Implement src/risk/position_sizer.py — 6-layer position sizing per calculate_position_v3() in second-evaluation.md: Layer 1 (strategy vol target), Layer 2 (ERC risk parity), Layer 3 (portfolio vol target 10%), Layer 4 (dynamic fractional Kelly 0.25-0.50), Layer 5 (CPPI), Layer 6 (correlation breaker) (FR-010)
- [X] T062 [US3] Implement src/risk/cppi.py — CPPI graduated drawdown control with configurable levels from YAML. Emit distinct log events on activation (FR-011)
- [X] T063 [US3] Implement src/risk/correlation.py — Rolling 21-day Pearson correlation between strategy daily returns + PCA (1st PC variance ratio). Emit distinct log events on trigger
- [X] T064 [US3] Implement src/risk/portfolio.py — Portfolio state management: track current drawdown, pairwise correlations, aggregate open risk, CPPI multiplier. Persist to DB for recovery on restart
- [X] T065 [US3] Implement src/cli/commands/status.py — `apex status`: display capital, drawdown %, CPPI state, aggregate risk, per-strategy P&L, correlation matrix

#### Carry Overlay & Additional Risk Rules (PRD coverage)

- [X] T113 [P] [US3] Write tests for carry conviction overlay in tests/unit/test_position_sizer.py — Rate differential alignment: carry_favors_usd (fed > ecb) + SELL → 1.20x, + BUY → 0.80x. Inverse for carry_favors_eur
- [X] T114 [US3] Implement carry conviction overlay in src/risk/position_sizer.py — carry_adjustment() returns 0.80-1.20 multiplier based on fed_rate vs ecb_rate vs trade direction. Applied after 6-layer sizing (FR-025)
- [X] T115 [US3] Implement max concurrent trades check in src/risk/portfolio.py — Max 3 open trades (one per active strategy). Queue signals for strategy with open trade until trade closes (FR-026)
- [X] T116 [US3] Implement execution timing queue in src/execution/order_manager.py — Signals outside 12:00-17:00 GMT with confidence < 0.70 queued for next preferred window. Asian session (23:00-07:00 GMT) signals require confidence > 0.70 (FR-023)

**Checkpoint**: US3 complete — all risk rules enforced. No trade can exceed 1.5%. CPPI activates on drawdown. Correlation breaker fires when strategies correlate. Carry overlay adjusts sizing.

---

## Phase 6: User Story 4 — Central Bank Communication Analysis (Priority: P2)

**Goal**: FOMC-RoBERTa classifies CB statements as hawkish/dovish/neutral, self-consistency check, tone delta computation

**Independent Test**: Feed historical FOMC statements to classifier and verify ≥ 70% agreement with known labels

### Tests for US4 (TDD)

- [X] T066 [P] [US4] Write tests for CB classifier in tests/unit/test_cb_classifier.py — Per-sentence classification, confidence-weighted aggregation, net_score range [-1, +1], label thresholds (>0.1 hawkish, <-0.1 dovish)
- [X] T067 [P] [US4] Write tests for self-consistency in tests/unit/test_self_consistency.py — 3 runs, agreement calculation, <60% agreement → confidence=0.0
- [X] T068 [P] [US4] Write tests for tone delta in tests/unit/test_cb_classifier.py — Delta = current_score - previous_score, verify shift detection

### Implementation for US4

- [X] T069 [US4] Implement src/llm/cb_classifier.py — FOMC-RoBERTa wrapper: load model once at startup, per-sentence classification, confidence-weighted aggregation, tone delta computation vs previous meeting (FR-009)
- [X] T070 [US4] Implement src/llm/self_consistency.py — Self-consistency classification: run N times (default 3) with temperature=0.3, check agreement. <60% agreement → confidence=0.0, discard as signal input (FR-014)
- [X] T071 [US4] Implement src/llm/sentiment.py — FinBERT wrapper: news headline sentiment scoring (-1.0 to +1.0)
- [X] T072 [US4] Implement src/llm/confidence.py — Confidence modulation: combine CB classification + news sentiment + self-consistency. Clamp modulation to ±15%, NEVER invert direction (FR-014)
- [X] T073 [US4] Implement src/llm/orchestrator.py — LangGraph workflow: Tier 1 local models (FOMC-RoBERTa, FinBERT, Fin-E5) → optional Tier 2/3 API calls. PostgresSaver checkpointing. Log model/tokens/latency/cost per call.

**Checkpoint**: US4 complete — CB statements classified, tone delta tracked, LLM confidence modulation active with ±15% guard

---

## Phase 7: User Story 5 — Backtest and Validate Strategies (Priority: P2)

**Goal**: Walk-Forward Analysis on Dukascopy/ALFRED data, DSR/PBO/Monte Carlo statistical validation, 30% haircut

**Independent Test**: Run full WFA pipeline on historical data and verify DSR ≥ 0.95, PBO < 0.50, MC p < 0.05

### Tests for US5 (TDD)

- [X] T074 [P] [US5] Write tests for transaction cost model in tests/unit/test_cost_model.py — Normal (1 pip), off-hours (2.5 pips), post-event (10-30 pips)
- [X] T075 [P] [US5] Write tests for statistical validation in tests/backtest/test_validation.py — DSR calculation with known Sharpe/n_trials/n_trades, PBO with known subset results, Monte Carlo with known sequence
- [X] T076 [P] [US5] Write tests for backtest engine in tests/backtest/test_strategy_a.py — Walk-forward window generation, IS/OOS splitting, WFE calculation

### Implementation for US5

- [X] T077 [US5] Implement src/clients/dukascopy.py — Dukascopy historical data downloader: .bi5 decompression, tick → H1/H4/D aggregation, gap validation (<4h gaps), date range support (2010-2025)
- [X] T078 [US5] Implement src/backtest/cost_model.py — Transaction cost model: time-of-day based (normal 1 pip, off-hours 2.5 pip, post-event 10-30 pip configurable) per Constitution Principle VI
- [X] T079 [US5] Implement src/backtest/engine.py — Walk-Forward Analysis engine: 8 rolling windows (75/25 split) on 2010-2021 data (development), holdout 2022-2025 (NEVER seen during dev). WFE per window, profitability check ≥ 6/8 OOS windows. No reoptimization on OOS results.
- [X] T080 [US5] Implement src/backtest/validation.py — Statistical validation: DSR (Bailey & Lopez de Prado 2014), PBO via CSCV (16 subsets), Monte Carlo permutation (10,000 shuffles). Apply 30% haircut to all metrics (FR-016)
- [X] T081 [US5] Implement src/backtest/reporting.py — Backtest result reports: per-window performance, aggregate metrics, statistical test results, pass/fail summary
- [X] T082 [US5] Implement src/cli/commands/backtest.py — `apex backtest run --strategy <A|B|C|all>`, `apex backtest validate`
- [X] T083 [US5] Write backtest-style tests for each strategy in tests/backtest/ — test_strategy_a.py (Donchian breakout on 2010-2015 snapshot), test_strategy_b.py (mean-reversion on ranging periods), test_strategy_c.py (event-driven with 10-30 pip costs)

#### Stress Tests & Validation (PRD coverage)

- [X] T117 [US5] Implement stress test runner in src/backtest/engine.py — Run all strategies against 6 specific stress periods: COVID crash (Mar 2020), USD rally (Sep-Oct 2022), SVB banking crisis (Mar 2023), low volatility (2017), Brexit vote (Jun 2016), Fed taper tantrum (May 2013). Verify no single-strategy DD > 30%, CPPI activates, correlation breaker fires during stress
- [X] T118 [US5] Implement barbell correlation validation in tests/backtest/test_validation.py — Verify Strategy A-B rolling 21-day correlation < 0.15 across full backtest period. Verify Strategy A-C and B-C correlations < 0.30 (SC-008)
- [X] T119 [US5] Implement holdout validation step in src/backtest/engine.py — Final out-of-sample test on 2022-2025 data (NEVER used during development/WFA). Report Sharpe, DD, win rate on holdout separately

**Checkpoint**: US5 complete — gold-standard backtesting pipeline works. Statistical validation gates paper trading.

---

## Phase 8: User Story 6 — Post-Trade Reflection and Learning (Priority: P3)

**Goal**: Automated post-trade reflection, BM25 memory for text, FAISS for pattern similarity, memory retrieval during analysis

**Independent Test**: Close a trade and verify reflection stored in BM25 memory; verify retrieval when similar situation occurs (similarity > 0.3)

### Tests for US6 (TDD)

- [X] T084 [P] [US6] Write tests for BM25 store in tests/unit/test_bm25_store.py — Store reflection, retrieve by similarity, threshold check (>0.3)
- [X] T085 [P] [US6] Write tests for FAISS store in tests/unit/test_faiss_store.py — Store event embedding, retrieve top-k similar, cosine similarity

### Implementation for US6

- [X] T086 [US6] Implement src/memory/bm25_store.py — 5 domain-specific BM25 memory stores (technical_memory, macro_memory, sentiment_memory, trader_memory, risk_memory). Store structured reflections (trade_id, lesson, most/least predictive). Retrieve top-k=2 per store by text similarity, threshold > 0.3. JSON file persistence with BM25 index rebuild on load (FR-020, FR-030)
- [X] T087 [US6] Implement src/memory/faiss_store.py — FAISS vector memory: Fin-E5 embeddings, IndexFlatIP, file-based persistence, thread-safe writes
- [X] T088 [US6] Implement src/llm/similarity.py — Fin-E5 + FAISS wrapper: encode events, find_similar_events(embedding, top_k=5), return outcomes with distances
- [X] T089 [US6] Implement src/execution/reflection.py — Post-trade reflection trigger: on trade close, analyze which data sources were most/least predictive, store in BM25 + FAISS memory, inject past memories into next analysis cycle context

#### Trust Weight Update (PRD coverage)

- [X] T120 [P] [US6] Write tests for trust weight update in tests/unit/test_bm25_store.py — Verify weights adjust ±10% for most/least predictive source, normalize to sum 1.0
- [X] T121 [US6] Implement trust weight update in src/execution/reflection.py — After reflection, adjust analyst trust weights: most_predictive *= 1.10, least_predictive *= 0.90, normalize. Initial weights: technical=0.25, macro=0.35, cross_asset=0.20, sentiment=0.20. Persist weights to DB (FR-031)

**Checkpoint**: US6 complete — system learns from closed trades, retrieves relevant memories for future analysis, trust weights adapt over time

---

## Phase 9: User Story 7 — Cross-Asset Signal Enhancement (Priority: P3)

**Goal**: VRP z-score, month-end rebalancing flow signal, EM FX stress composite

**Independent Test**: Verify VRP, month-end flow, and EM stress calculations against known historical values

### Tests for US7 (TDD)

- [X] T090 [P] [US7] Write tests for VRP calculator in tests/unit/test_cross_asset.py — IV - RV, z-score standardization against 1-year trailing, known input/output pairs
- [X] T091 [P] [US7] Write tests for month-end flow signal in tests/unit/test_cross_asset.py — S&P500 vs STOXX600 differential, 3 business days window, signal direction
- [X] T092 [P] [US7] Write tests for EM FX stress composite in tests/unit/test_cross_asset.py — USD/MXN + USD/ZAR + USD/TRY z-scores, >1 SD simultaneous → flag

### Implementation for US7

- [X] T093 [US7] Implement src/clients/cme.py — CME/Nasdaq Data Link client: EUR/USD options implied volatility data
- [X] T094 [US7] Implement src/data/cross_asset.py — Cross-asset signal calculators: calculate_vrp() (IV-RV, z-score), month_end_flow_signal() (SP500 vs STOXX600 MTD return diff), em_fx_stress_composite() (USD/MXN+ZAR+TRY z-scores) (FR-017, FR-018, FR-019)
- [X] T095 [US7] Integrate cross-asset signals into position sizing Layer 1 adjustment in src/risk/position_sizer.py — VRP z-score > 1.5 → boost Strategy B, VRP z-score < -1.0 → boost Strategy A

**Checkpoint**: US7 complete — unique cross-asset signals active, feeding into position sizing

---

## Phase 10: User Story 1 Enhancement — Meta-Labeling (P1 refinement)

**Goal**: Train meta-labeling Random Forest, SHAP analysis, feature pruning

**Independent Test**: Train RF on historical data, verify SHAP analysis runs and features with |SHAP| < 0.01 are removed

### Tests for Meta-Labeling (TDD)

- [X] T096 [P] [US1] Write tests for triple-barrier labeling in tests/unit/test_meta_labeling.py — Given entry, SL, TP, time_stop → label (1=profit, 0=loss, -1=timeout)
- [X] T097 [P] [US1] Write tests for SHAP analysis in tests/unit/test_meta_labeling.py — Verify features with mean |SHAP| < 0.01 are identified for removal

### Implementation for Meta-Labeling

- [X] T098 [US1] Implement src/meta_labeling/labeler.py — Triple-barrier labeling (Lopez de Prado Ch.3): given entry, 2xATR SL, 4xATR TP, time_stop → labels
- [X] T099 [US1] Implement src/meta_labeling/model.py — Random Forest training on 1H features (RSI, BB position, volume delta, time-of-day, VRP). Predict P(profit) > 0.5 → take trade (FR-006)
- [X] T100 [US1] Implement src/meta_labeling/shap_analysis.py — SHAP TreeExplainer on RF model. Summary plot. Remove features with mean |SHAP| < 0.01. Per-regime analysis (FR-021)

**Checkpoint**: Meta-labeling RF filters Strategy A trades. SHAP prunes irrelevant features.

---

## Phase 11: Polish & Cross-Cutting Concerns

**Purpose**: Integration testing, performance validation, hardening

- [X] T101 Write end-to-end integration test in tests/integration/test_signal_pipeline.py — Full pipeline: data ingestion → indicators → regime → strategies → meta-labeling → LLM modulation → 6-layer sizing → signal card output
- [X] T102 [P] Implement crash recovery logic in src/scheduler/jobs.py — On startup: recover portfolio state from DB, mark GENERATED/PRESENTED signals as EXPIRED, resume at next scheduled cycle
- [X] T103 [P] Implement `apex setup models` CLI command in src/cli/commands/run.py — Download FOMC-RoBERTa, FinBERT, Fin-E5 models on first run
- [X] T104 Create Dockerfile and update config/docker-compose.yaml — Multi-stage build for APEX app + PostgreSQL service
- [X] T105 [P] Run ruff check + mypy --strict across entire src/ and fix all violations
- [X] T106 [P] Run pytest --cov=src --cov-report=term-missing and verify ≥ 80% line coverage
- [X] T107 Validate quickstart.md end-to-end — Follow every step on a clean environment
- [X] T108 [P] Add structured log events for regime transitions, CPPI activations, and correlation breaker triggers per Constitution Principle VII

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — start immediately
- **Phase 2 (Foundational)**: Depends on Phase 1 — BLOCKS all user stories
- **Phases 3-5 (US1, US2, US3)**: All P1, depend on Phase 2. US2 depends on US1 signals. US3 integrates with US1+US2.
- **Phases 6-7 (US4, US5)**: P2, depend on Phase 2. US4 enhances US1 signals. US5 needs strategies from US1.
- **Phases 8-9 (US6, US7)**: P3, depend on Phase 2. US6 needs trades from US2. US7 feeds into US3.
- **Phase 10 (Meta-Labeling)**: Refines US1, needs historical data from US5.
- **Phase 11 (Polish)**: Depends on all desired user stories being complete.

### User Story Dependencies

```
Phase 2 (Foundation) ─── BLOCKS ALL ───┐
                                        ├─→ US1 (Signal) ─→ US2 (Execution) ─→ US6 (Reflection)
                                        ├─→ US3 (Risk) ← integrates with US1+US2
                                        ├─→ US4 (CB Analysis) → enhances US1
                                        ├─→ US5 (Backtest) ← needs US1 strategies
                                        ├─→ US7 (Cross-Asset) → feeds US3
                                        └─→ Phase 10 (Meta-Label) ← refines US1
```

### Within Each User Story

1. Tests MUST be written and FAIL before implementation (Red)
2. Implement minimum code to pass (Green)
3. Refactor while keeping tests green
4. Commit: `test(scope): add tests for X` then `feat(scope): implement X`

### Parallel Opportunities

**Within phases** (same file-independent tasks marked [P]):
- Phase 1: T003-T007 all parallel
- Phase 2: T013-T021 all parallel (interfaces + configs)
- All test tasks within each US are parallel (different test files)

**Across phases** (after Phase 2 completes):
- US1, US4, US5, US7 can start in parallel (different agent domains)
- US2 requires US1 signals
- US3 requires US1 signal generation for integration
- US6 requires US2 trade execution

---

## Parallel Example: User Story 1

```bash
# Launch all US1 tests together (TDD Red phase):
T024: tests/unit/test_indicators.py
T025: tests/unit/test_regime.py
T026-T029: tests/unit/test_strategies.py, test_surprise.py
T030-T032: tests/integration/test_*.py

# Launch all US1 data clients together:
T033: src/clients/oanda.py
T034: src/clients/fred.py
T035: src/clients/finnhub.py
T109: src/clients/ecb.py
T110: src/clients/cot.py
T111: src/clients/myfxbook.py

# Launch US1 + US4 + US7 in parallel (different domains):
Agent 1 (Signal): US1 strategies + regime
Agent 2 (LLM): US4 CB classifier + sentiment
Agent 3 (Data): US7 cross-asset signals
```

---

## Implementation Strategy

### MVP First (US1 + US2 + US3)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Complete Phase 3: US1 — Signal Generation
4. Complete Phase 4: US2 — Trade Execution
5. Complete Phase 5: US3 — Risk Management
6. **STOP and VALIDATE**: End-to-end signal → approve → execute with risk management
7. This is the working MVP — a trader can receive and execute signals

### Incremental Delivery

1. Setup + Foundational → Foundation ready
2. US1 → Signal cards appear → Demo
3. US2 → Trades execute on OANDA → Demo
4. US3 → Risk rules enforced → Deployable MVP
5. US5 → Backtest validation → Go/No-Go gate for paper trading
6. US4 → CB analysis enhances signals → Better edge
7. US7 → Cross-asset signals → Unique edge
8. US6 → Reflection/learning → Long-term improvement
9. Phase 10 → Meta-labeling → Better trade filtering

### Parallel Team Strategy (7 Expert Agents)

After Phase 2 completes:

| Agent | Stories | Domain |
|-------|---------|--------|
| Data Agent | US1 (clients), US7 (cross-asset) | src/data/, src/clients/ |
| Signal Agent | US1 (regime, strategies), Phase 10 (meta-labeling) | src/signals/, src/regime/, src/meta_labeling/ |
| Strategy Agent | US1 (A/B/C logic) | src/strategies/ |
| Risk Agent | US3 (6-layer sizing, CPPI, correlation) | src/risk/ |
| LLM Agent | US4 (CB classifier, sentiment, self-consistency) | src/llm/, src/memory/ |
| Execution Agent | US2 (orders, trade tracking) | src/execution/ |
| Backtest Agent | US5 (WFA, validation, cost model) | src/backtest/ |

---

## Notes

- [P] tasks = different files, no dependencies within the same phase
- [Story] label maps task to specific user story for traceability
- Constitution Principle III: TDD is NON-NEGOTIABLE — all tests written before implementation
- Constitution Principle V: Each agent domain owns its directories exclusively
- Constitution Principle VIII: All parameters in YAML, not hardcoded
- Commit convention: `test(scope): add tests for X` → `feat(scope): implement X`
- Stop at any checkpoint to validate story independently
- Total estimated tasks: 121
