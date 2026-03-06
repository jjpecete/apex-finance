# Tasks: APEX Platform API

**Input**: Design documents from `/specs/004-platform-api/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/api.md, quickstart.md

**Tests**: Included per constitution Principle III (TDD mandatory).

**Organization**: Tasks grouped by user story in priority order (P1 → P2 → P3).

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story (US1-US10)
- Exact file paths included

---

## Phase 1: Setup

**Purpose**: Add dependencies and create directory structure

- [x] T001 Add FastAPI, uvicorn, twelvedata dependencies to pyproject.toml and run `uv sync`
- [x] T002 Create `src/api/` directory structure with `__init__.py` files: `src/api/__init__.py`, `src/api/routers/__init__.py`, `src/api/schemas/__init__.py`
- [x] T003 [P] Create test directories: `tests/unit/api/__init__.py`, `tests/integration/api/__init__.py`, `tests/contract/api/__init__.py`
- [x] T004 [P] Add `ApiSettings` and `TwelveDataSettings` to `src/config/settings.py` (host, port, cors_origins, twelve_data_api_key, poll_interval, daily_limit)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that ALL user stories depend on

**CRITICAL**: No user story work can begin until this phase is complete

- [x] T005 Implement common Pydantic schemas in `src/api/schemas/common.py`: `PaginationParams`, `PaginatedResponse[T]`, `ErrorResponse`, `ErrorDetail`
- [x] T006 Implement app factory `create_app()` with lifespan in `src/api/app.py`: FastAPI instance, CORS middleware, structured request logging (request ID, method, path, duration, status), exception handlers mapping common exceptions to `ErrorResponse` format (404, 409, 422, 500, 503), router includes, lifespan (init orchestrator + scheduler + event bus)
- [x] T007 Implement dependency injection in `src/api/deps.py`: `get_settings()`, `get_db_session()`, `get_orchestrator()`, `get_event_bus()`
- [x] T008 [P] Write unit test for EventBus in `tests/unit/api/test_events.py`: test publish/subscribe, broadcast to multiple queues, full queue drops, event buffer stores last 1000, replay from event_id (RED — must fail before T010)
- [x] T009 [P] Write unit test for TwelveDataClient in `tests/unit/api/test_twelve_data.py`: mock twelvedata SDK, verify credit counting, verify polling start/stop, verify daily limit cutoff at 750, verify weekend skip (RED — must fail before T011)
- [x] T010 Implement EventBus and SSEConnectionManager in `src/api/events.py`: `Event` dataclass, `EventBus` with publish/subscribe, `SSEConnectionManager` with per-client `asyncio.Queue(maxsize=100)` and broadcast fan-out, in-memory event buffer (last 1000 events for replay) (GREEN — T008 must pass)
- [x] T011 Implement Twelve Data client in `src/clients/twelve_data.py`: `TwelveDataClient` wrapping twelvedata SDK with async via `asyncio.to_thread()`, credit counter (daily/per-min), smart polling start/stop, rate limit safety margin at 750/day, skip polling during weekends (Fri 22:00 - Sun 22:00 UTC) (GREEN — T009 must pass)
- [x] T012 Implement health router in `src/api/routers/health.py`: `GET /api/health` returning status, version, DB connectivity, scheduler state, uptime
- [x] T013 Write integration test for health endpoint in `tests/integration/api/test_health.py`: verify 200 response, JSON shape matches contract, DB status field present; verify 503 with ErrorResponse when DB unavailable

**Checkpoint**: Foundation ready — API starts, health endpoint works, event bus operational

---

## Phase 3: User Story 1 — View Portfolio Dashboard (P1) MVP

**Goal**: Trader sees portfolio status (balance, NAV, P&L, drawdown, CPPI, risk) via a single endpoint

**Independent Test**: `curl http://localhost:8000/api/portfolio/status` returns all 8 fields with correct types

### Tests for US1

- [x] T014 [P] [US1] Contract test for `GET /api/portfolio/status` in `tests/contract/api/test_portfolio_contract.py`: verify response shape matches `contracts/api.md` Section 1 (all 8 fields as strings, `open_trade_count` as int, `updated_at` as ISO datetime)
- [x] T015 [P] [US1] Integration test for portfolio endpoint in `tests/integration/api/test_portfolio.py`: create TestClient, call endpoint, verify values match `orchestrator.get_status()` output; test demo mode returns default balance

### Implementation for US1

- [x] T016 [P] [US1] Create portfolio schema in `src/api/schemas/portfolio.py`: `PortfolioStatusResponse` with balance, nav, unrealized_pl, drawdown_pct, max_drawdown_pct (all str), open_trade_count (int), cppi_multiplier, aggregate_risk_pct (str), updated_at (datetime)
- [x] T017 [US1] Implement portfolio router in `src/api/routers/portfolio.py`: `GET /api/portfolio/status` calling `orchestrator.get_status()`, mapping dict to `PortfolioStatusResponse`
- [x] T018 [US1] Register portfolio router in `src/api/app.py`

**Checkpoint**: Portfolio dashboard endpoint works — `curl /api/portfolio/status` returns all fields

---

## Phase 4: User Story 2 — Browse and Act on Signals (P1)

**Goal**: Trader lists signals (paginated, filterable), views detail with component scores + agent reasoning, and performs approve/reject/modify actions

**Independent Test**: List signals, get detail with reasoning, approve a signal, verify status transition

### Tests for US2

- [x] T019 [P] [US2] Contract test for signal endpoints in `tests/contract/api/test_signals_contract.py`: verify list response pagination shape, detail response has `component_scores` and `reasoning` array, action responses return updated status
- [x] T020 [P] [US2] Integration test for signal CRUD in `tests/integration/api/test_signals.py`: seed DB with test signals, test list/filter/detail/approve/reject/modify, verify state transitions (generated→approved, generated→rejected), verify 409 on invalid transition (approved→approved), verify 404 on missing signal

### Implementation for US2

- [x] T021 [P] [US2] Create signal schemas in `src/api/schemas/signals.py`: `SignalSummaryResponse` (list item), `ComponentScoresResponse`, `AgentReasoningResponse`, `SignalDetailResponse` (includes component_scores + reasoning[]), `SignalListResponse` (PaginatedResponse), `RejectRequest` (reason: str), `ModifyRequest` (stop_loss: str | None, take_profit: str | None)
- [x] T022 [US2] Implement signals router in `src/api/routers/signals.py`: `GET /api/signals` (paginated, filterable by status via `get_recent_signals`/`get_signals_by_status`), `GET /api/signals/{signal_id}` (detail with `get_signal` + `get_reasoning_for_signal`), `POST /api/signals/{signal_id}/approve` (`update_signal_status`), `POST /api/signals/{signal_id}/reject`, `POST /api/signals/{signal_id}/modify`
- [x] T023 [US2] Register signals router in `src/api/app.py`

**Checkpoint**: Signal list/detail/approve/reject/modify all work end-to-end

---

## Phase 5: User Story 10 — Trigger Analysis Cycle On-Demand (P1)

**Goal**: Trader triggers a full pipeline cycle via POST, gets back signals + regime + portfolio. Concurrent triggers rejected.

**Independent Test**: `curl -X POST /api/pipeline/trigger` returns generated signals; second concurrent call returns 409

### Tests for US10

- [x] T024 [P] [US10] Contract test for pipeline trigger in `tests/contract/api/test_pipeline_contract.py`: verify 200 response has `status`, `signals_generated`, `signals[]`, `regime`, `portfolio`, `duration_seconds`; verify 409 has error code `CYCLE_IN_PROGRESS`
- [x] T025 [P] [US10] Integration test for pipeline trigger in `tests/integration/api/test_pipeline.py`: trigger cycle in demo mode, verify signals returned; test concurrent rejection with asyncio.Lock

### Implementation for US10

- [x] T026 [P] [US10] Create pipeline schemas in `src/api/schemas/pipeline.py`: `PipelineTriggerResponse` (status, signals_generated, signals[], regime, portfolio, duration_seconds)
- [x] T027 [US10] Implement pipeline router in `src/api/routers/pipeline.py`: `POST /api/pipeline/trigger` with `asyncio.Lock` to prevent concurrent cycles, runs `orchestrator.check_and_inject_events()` + `orchestrator.run_cycle()` + `orchestrator.persist_signals()`, publishes `cycle.completed` and `signal.new` events to EventBus, returns results
- [x] T028 [US10] Register pipeline router in `src/api/app.py`

**Checkpoint**: Manual trigger works; concurrent rejection works

---

## Phase 6: User Story 3 — Receive Real-Time Updates (P1)

**Goal**: SSE stream delivers events (signal.new, cycle.completed, regime.changed, price.updated, portfolio.updated, etc.) to connected clients. Twelve Data smart polling pushes price updates. Reconnection with Last-Event-ID replays missed events.

**Independent Test**: Open SSE stream, trigger a cycle, verify events arrive within 2s

**Note**: EventBus and TwelveDataClient unit tests are in Phase 2 (T008, T009) since they are foundational infrastructure.

### Tests for US3

- [x] T029 [P] [US3] Integration test for SSE stream in `tests/integration/api/test_stream.py`: connect to `/api/stream`, publish event to bus, verify SSE event received with correct `event:` and `data:` fields; test Last-Event-ID replay

### Implementation for US3

- [x] T030 [P] [US3] Create stream schemas in `src/api/schemas/stream.py`: `SSEEventPayload` union type for all event types (SignalNewPayload, PriceUpdatedPayload, RegimeChangedPayload, CycleCompletedPayload, PortfolioUpdatedPayload, etc.)
- [x] T031 [US3] Implement stream router in `src/api/routers/stream.py`: `GET /api/stream` using FastAPI `EventSourceResponse`, reads from per-client queue via `SSEConnectionManager.connect()`, yields `ServerSentEvent` with event type/id/data, supports `Last-Event-ID` header for replay, cleanup on disconnect
- [x] T032 [US3] Wire EventBus to pipeline orchestrator: modify `src/api/app.py` lifespan to pass event_bus reference to scheduler callbacks; when orchestrator completes a cycle, publish `cycle.completed` + `signal.new` events; when regime changes, publish `regime.changed`; when portfolio updates, publish `portfolio.updated`
- [x] T033 [US3] Implement Twelve Data smart poller in `src/api/app.py` or `src/api/events.py`: background asyncio task that polls `TwelveDataClient.get_price()` every `poll_interval` seconds when SSE clients are connected, publishes `price.updated` events, stops when no clients connected
- [x] T034 [US3] Register stream router in `src/api/app.py`

**Checkpoint**: SSE stream delivers all event types; Twelve Data polling pushes price updates; reconnection replays missed events

---

## Phase 7: User Story 4 — View Ingested Market Data (P2)

**Goal**: Trader views OHLCV candles (H1/H4/D), 18 technical indicators, and regime classification

**Independent Test**: `curl /api/market/candles?timeframe=H4&count=10` returns 10 bars; `curl /api/market/indicators` returns all 18 fields; `curl /api/market/regime` returns regime + detectors_agree

### Tests for US4

- [x] T035 [P] [US4] Contract test for market endpoints in `tests/contract/api/test_market_contract.py`: verify candle response has `pair`, `timeframe`, `data[]` with OHLCV fields; indicator response has all 18 fields; regime response has `regime`, `confidence`, `adx_value`, `hmm_state`, `detectors_agree`
- [x] T036 [P] [US4] Integration test for market data in `tests/integration/api/test_market.py`: seed DB with OHLCV + indicator + regime records, call each endpoint, verify returned data matches seeded records

### Implementation for US4

- [x] T037 [P] [US4] Create market schemas in `src/api/schemas/market.py`: `CandleBarResponse`, `CandleListResponse` (pair, timeframe, data[]), `IndicatorSetResponse` (all 18 fields as str|None), `RegimeResponse` (regime, confidence, adx_value, hmm_state, detectors_agree, updated_at)
- [x] T038 [US4] Implement market router in `src/api/routers/market.py`: `GET /api/market/candles` (query: pair, timeframe, count — calls `get_candles()`), `GET /api/market/indicators` (query: pair, timeframe — calls latest TechnicalIndicator from DB), `GET /api/market/regime` (calls `get_latest_regime()`)
- [x] T039 [US4] Register market router in `src/api/app.py`

**Checkpoint**: Candles, indicators, and regime endpoints all return correct data

---

## Phase 8: User Story 5 — View Macro & Sentiment Data (P2)

**Goal**: Trader views macro context (rates, CPI, GDP), economic calendar, news with sentiment, COT positioning, retail sentiment

**Independent Test**: `curl /api/macro/context` returns all 7 macro fields; `curl /api/macro/calendar` returns events; `curl /api/macro/news` returns headlines with sentiment_score

### Tests for US5

- [x] T040 [P] [US5] Contract test for macro endpoints in `tests/contract/api/test_macro_contract.py`: verify context response has all rate/CPI/GDP fields; calendar has events array with required fields; news has pagination; COT has net_speculative; sentiment has long_pct/short_pct
- [x] T041 [P] [US5] Integration test for macro data in `tests/integration/api/test_macro.py`: seed DB with MacroIndicator, EconomicEvent, NewsArticle, COTReport, RetailSentiment records, verify each endpoint returns seeded data

### Implementation for US5

- [x] T042 [P] [US5] Create macro schemas in `src/api/schemas/macro.py`: `MacroContextResponse` (fed_funds_rate, ecb_deposit_rate, rate_differential, us_cpi_yoy, eu_cpi_yoy, us_gdp_qoq, eu_gdp_qoq), `CalendarEventResponse`, `CalendarListResponse`, `NewsArticleResponse`, `NewsListResponse` (paginated), `COTResponse`, `SentimentResponse`
- [x] T043 [US5] Implement macro router in `src/api/routers/macro.py`: `GET /api/macro/context` (aggregates `get_latest_macro()` for each indicator), `GET /api/macro/calendar` (query: date, impact — calls `get_upcoming_events()`), `GET /api/macro/news` (paginated — queries NewsArticle), `GET /api/macro/cot` (calls `get_latest_cot()`), `GET /api/macro/sentiment` (calls `get_latest_sentiment()`)
- [x] T044 [US5] Register macro router in `src/api/app.py`

**Checkpoint**: All 5 macro/sentiment endpoints return correct data

---

## Phase 9: User Story 6 — View Cross-Asset & Risk Data (P2)

**Goal**: Trader views DXY, yields, gold, equity returns, VRP, EM stress, month-end flows

**Independent Test**: `curl /api/cross-asset` returns all fields with values or explicit null

### Tests for US6

- [x] T045 [P] [US6] Contract test for cross-asset endpoint in `tests/contract/api/test_cross_asset_contract.py`: verify response has dxy, us10y, de10y, xau_usd, sp500_return_mtd, stoxx600_return_mtd, vrp_zscore, em_stress (nested), month_end_flow (nested)
- [x] T046 [P] [US6] Integration test for cross-asset data in `tests/integration/api/test_cross_asset.py`: seed CrossAssetPrice, VarianceRiskPremium, EMFXStress, MonthEndFlow records, verify endpoint returns aggregated data

### Implementation for US6

- [x] T047 [P] [US6] Create cross-asset schemas in `src/api/schemas/cross_asset.py`: `EMStressResponse`, `MonthEndFlowResponse`, `CrossAssetResponse` (all fields from contract)
- [x] T048 [US6] Implement cross-asset router in `src/api/routers/cross_asset.py`: `GET /api/cross-asset` aggregating `get_cross_asset_prices()`, `get_latest_vrp()`, `get_latest_em_stress()`, `get_latest_month_end_flow()`
- [x] T049 [US6] Register cross-asset router in `src/api/app.py`

**Checkpoint**: Cross-asset endpoint returns aggregated multi-source data

---

## Phase 10: User Story 7 — Manage Trades (P2)

**Goal**: Trader views open/closed trades with P&L, views trade detail with associated reflection

**Independent Test**: `curl /api/trades?status=open` returns filtered list; `curl /api/trades/{id}` includes reflection for closed trades

### Tests for US7

- [x] T050 [P] [US7] Contract test for trade endpoints in `tests/contract/api/test_trades_contract.py`: verify list response has pagination and trade fields; detail response includes nested `reflection` object for closed trades
- [x] T051 [P] [US7] Integration test for trade management in `tests/integration/api/test_trades.py`: seed Trade + Signal + Reflection records, test list with status filter, test detail with reflection, test detail without reflection (open trade)

### Implementation for US7

- [x] T052 [P] [US7] Create trade schemas in `src/api/schemas/trades.py`: `TradeResponse` (list item), `ReflectionResponse`, `TradeDetailResponse` (includes optional reflection), `TradeListResponse` (paginated)
- [x] T053 [US7] Implement trades router in `src/api/routers/trades.py`: `GET /api/trades` (paginated, filterable by status — calls `get_trades()` / `get_open_trades()`), `GET /api/trades/{trade_id}` (calls `get_trade()` + `get_reflection_for_trade()`)
- [x] T054 [US7] Register trades router in `src/api/app.py`

**Checkpoint**: Trade list/detail with reflection works end-to-end

---

## Phase 11: User Story 8 — Run and View Backtests (P3)

**Goal**: Trader triggers WFA for specified strategies, views results with aggregate metrics + per-window breakdowns

**Independent Test**: `curl -X POST /api/backtest/run -d '{"strategies":["A"]}'` returns WFA results

### Tests for US8

- [x] T055 [P] [US8] Contract test for backtest endpoints in `tests/contract/api/test_backtest_contract.py`: verify response has `results[]` with strategy_id, total_return, sharpe_ratio, max_drawdown, win_rate, profit_factor, num_trades, and `windows[]` array
- [x] T056 [P] [US8] Integration test for backtest execution in `tests/integration/api/test_backtest.py`: mock BacktestEngine.run_wfa to return fixture data, verify API response maps correctly; test 409 on concurrent backtest

### Implementation for US8

- [x] T057 [P] [US8] Create backtest schemas in `src/api/schemas/backtest.py`: `BacktestRequest` (strategies: list[str], from_date: str | None, to_date: str | None), `WFAWindowResponse`, `BacktestStrategyResult`, `BacktestResponse` (results[])
- [x] T058 [US8] Implement backtest router in `src/api/routers/backtest.py`: `POST /api/backtest/run` with asyncio.Lock for concurrency, instantiates `BacktestEngine`, calls `run_wfa()` per strategy, maps `WFAResult` to response schema
- [x] T059 [US8] Register backtest router in `src/api/app.py`

**Checkpoint**: Backtest trigger returns WFA results; concurrent rejection works

---

## Phase 12: User Story 9 — View Strategy Configuration & Trust Weights (P3)

**Goal**: Trader views all 3 strategy configurations (parameters, regime filters) and current trust weights

**Independent Test**: `curl /api/config/strategies` returns 3 strategies; `curl /api/config/trust-weights` returns 4 weights summing to 1.0

### Tests for US9

- [x] T060 [P] [US9] Contract test for config endpoints in `tests/contract/api/test_config_contract.py`: verify strategies response has 3 entries with id/name/type/parameters/regime_filter; trust-weights has weights dict + adjustment_step + source
- [x] T061 [P] [US9] Integration test for config endpoints in `tests/integration/api/test_config.py`: verify strategies match settings, verify trust weights match orchestrator state

### Implementation for US9

- [x] T062 [P] [US9] Create config schemas in `src/api/schemas/config.py`: `StrategyParametersResponse`, `StrategyConfigResponse`, `StrategiesListResponse`, `TrustWeightsResponse`
- [x] T063 [US9] Implement config router in `src/api/routers/config.py`: `GET /api/config/strategies` (reads from Settings — strategy_a, strategy_b, strategy_c), `GET /api/config/trust-weights` (reads from orchestrator's current trust weights)
- [x] T064 [US9] Register config router in `src/api/app.py`

**Checkpoint**: Strategy config and trust weights visible via API

---

## Phase 13: Polish & Cross-Cutting Concerns

**Purpose**: Docker, env updates, regression testing, API docs

- [x] T065 [P] Update `Dockerfile` CMD to run `uvicorn src.api.app:create_app --factory --host 0.0.0.0 --port 8000`
- [x] T066 [P] Update `config/docker-compose.yaml`: add `TWELVE_DATA_API_KEY`, `CORS_ORIGINS`, `API_HOST`, `API_PORT` env vars to apex service
- [x] T067 [P] Update `.env.example` with new env vars: `TWELVE_DATA_API_KEY`, `TWELVE_DATA_POLL_INTERVAL`, `TWELVE_DATA_DAILY_LIMIT`, `API_HOST`, `API_PORT`, `CORS_ORIGINS`
- [x] T068 [P] Customize FastAPI OpenAPI docs: title "APEX Platform API", description, version, tag groupings matching router domains
- [x] T069 Regression test: verify `apex run --once --demo` still works unchanged after all API changes (no import side effects)
- [x] T070 Run full test suite: `pytest tests/ -q` — all existing + new tests pass
- [x] T071 Run linting: `ruff check src/ tests/` — zero errors
- [x] T072 Run quickstart.md validation: start API, execute all curl commands from quickstart.md, verify responses

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 — BLOCKS all user stories
- **US1 (Phase 3)**: Depends on Phase 2 — MVP target
- **US2 (Phase 4)**: Depends on Phase 2 — can parallel with US1
- **US10 (Phase 5)**: Depends on Phase 2 — can parallel with US1/US2
- **US3 (Phase 6)**: Depends on Phase 2 (EventBus T010, TwelveData T011 included) — can parallel with US1/US2/US10
- **US4-US7 (Phases 7-10)**: Depend on Phase 2 — all P2 stories can run in parallel
- **US8-US9 (Phases 11-12)**: Depend on Phase 2 — P3 stories can run in parallel
- **Polish (Phase 13)**: Depends on all desired user stories complete

### User Story Dependencies

| Story | Depends On | Can Parallel With |
|-------|-----------|-------------------|
| US1 (Portfolio) | Phase 2 only | US2, US3, US10, US4-US9 |
| US2 (Signals) | Phase 2 only | US1, US3, US10, US4-US9 |
| US10 (Trigger) | Phase 2 only | US1, US2, US3, US4-US9 |
| US3 (Real-Time) | Phase 2 only | US1, US2, US10, US4-US9 |
| US4 (Market) | Phase 2 only | All other stories |
| US5 (Macro) | Phase 2 only | All other stories |
| US6 (Cross-Asset) | Phase 2 only | All other stories |
| US7 (Trades) | Phase 2 only | All other stories |
| US8 (Backtest) | Phase 2 only | All other stories |
| US9 (Config) | Phase 2 only | All other stories |

### Within Each User Story

1. Tests MUST be written and FAIL before implementation (Red)
2. Schemas before routers (schemas are independent, routers depend on schemas)
3. Router implementation (Green)
4. Register router in app.py
5. Verify tests pass (Green)

### Parallel Opportunities

**Phase 2 (Foundation)**:
- T005 (schemas), T008 (EventBus test), T009 (TwelveData test) can all run in parallel
- T006 (app factory) and T007 (deps) have light coupling but can be parallelized
- T010 (EventBus impl) depends on T008; T011 (TwelveData impl) depends on T009
- T012 (health router) and T013 (health test) can run after T006/T007

**P1 Stories (Phases 3-6)**:
- US1, US2, US10 are fully independent — can be implemented by 3 agents in parallel
- US3 depends on Phase 2 completing (EventBus + TwelveData already built there)

**P2 Stories (Phases 7-10)**:
- US4, US5, US6, US7 are fully independent — can be implemented by 4 agents in parallel

**P3 Stories (Phases 11-12)**:
- US8, US9 are fully independent — can be implemented by 2 agents in parallel

---

## Parallel Example: All P1 Stories

```bash
# After Phase 2 completes, launch all P1 stories simultaneously:

# Agent 1: US1 (Portfolio)
T014 → T015 → T016 → T017 → T018

# Agent 2: US2 (Signals)
T019 → T020 → T021 → T022 → T023

# Agent 3: US10 (Pipeline Trigger)
T024 → T025 → T026 → T027 → T028

# Agent 4: US3 (Real-Time)
T029 → T030 → T031 → T032 → T033 → T034
```

---

## Implementation Strategy

### MVP First (Phase 1 + 2 + US1)

1. Complete Phase 1: Setup (T001-T004)
2. Complete Phase 2: Foundational (T005-T013)
3. Complete Phase 3: US1 Portfolio (T014-T018)
4. **STOP and VALIDATE**: `curl /api/portfolio/status` works
5. Deploy/demo if ready

### P1 Complete (add US2 + US10 + US3)

1. Add US2: Signals (T019-T023)
2. Add US10: Pipeline Trigger (T024-T028)
3. Add US3: Real-Time (T029-T034)
4. **VALIDATE**: Full real-time dashboard experience works

### P2 Complete (add US4-US7)

1. Add US4-US7 in parallel (T035-T054)
2. **VALIDATE**: All market/macro/cross-asset/trade data visible

### Full Feature (add US8-US9 + Polish)

1. Add US8-US9 in parallel (T055-T064)
2. Complete Polish (T065-T072)
3. **VALIDATE**: Full quickstart.md validation passes

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Constitution Principle III (TDD) mandates test tasks — EventBus (T008) and TwelveData (T009) tests precede their implementations (T010, T011)
- All Decimal values serialized as strings per data-model.md
- EventBus test+impl (T008→T010) is foundational — many stories publish events through it
- Twelve Data client test+impl (T009→T011) is only consumed by US3 but is foundational to avoid late integration pain
- Router registration (T018, T023, T028, T034, T039, T044, T049, T054, T059, T064) can be batched if implementing sequentially
- Commit after each task or logical group: `feat(api): implement X` per commit convention
