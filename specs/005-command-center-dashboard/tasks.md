# Tasks: APEX Command Center Dashboard

**Input**: Design documents from `/specs/005-command-center-dashboard/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/new-api-endpoints.md, quickstart.md

**Tests**: Backend endpoint tests mandatory per Constitution Principle III (TDD). Frontend display components are exempt — presentation-only React components are not deterministic calculations; Vitest + RTL available for optional integration tests.

**Organization**: Tasks are grouped by user story (US1–US7) to enable independent implementation and testing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2)
- Exact file paths included in descriptions

## Path Conventions

- **Backend**: `src/` at repository root (existing FastAPI)
- **Frontend**: `frontend/` at repository root (new SPA)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Initialize the frontend project with React 19, Vite, Tailwind, and core tooling

- [x] T001 Initialize Vite 6 + React 19 + TypeScript project in `frontend/` with `package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`
- [x] T002 Configure Tailwind CSS 4 with dark theme tokens in `frontend/tailwind.config.ts` and `frontend/postcss.config.js`
- [x] T003 [P] Initialize shadcn/ui and install base components (Card, Badge, Button, Table, Tabs, Tooltip, ScrollArea, Separator, Skeleton) in `frontend/src/components/ui/`
- [x] T004 [P] Configure Vitest + React Testing Library in `frontend/vitest.config.ts` and `frontend/vitest.setup.ts`
- [x] T005 [P] Create environment config in `frontend/.env` with `VITE_API_BASE_URL`, `VITE_POLLING_INTERVAL_FAST`, `VITE_POLLING_INTERVAL_MEDIUM`, `VITE_POLLING_INTERVAL_SLOW`
- [x] T006 [P] Configure ESLint + Prettier for TypeScript/React in `frontend/eslint.config.js` and `frontend/.prettierrc`
- [x] T007 [P] Install runtime dependencies: `lightweight-charts`, `@tanstack/react-query`, `zustand`, `lucide-react`, `axios`, `clsx`, `tailwind-merge`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: API client, TypeScript types, base layout, Zustand store, and new backend endpoints

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

### Frontend Foundation

- [x] T008 Create API client with base URL config, error interceptor, and request helpers in `frontend/src/api/client.ts`
- [x] T009 [P] Define all TypeScript interfaces matching API schemas (PortfolioSnapshot, Signal, MarketRegime, Candle, TechnicalIndicators, MacroContext, CalendarEvent, LiveCalendarEvent, NewsArticle, SentimentSummary, COTReport, CrossAssetData, StrategyConfig, TrustWeights, LLMPipelineStatus, PipelineCycleReport) in `frontend/src/api/types.ts`
- [x] T010 [P] Create Zustand dashboard store (selectedTimeframe, visibleIndicators, panelCollapse, selectedSignalId) in `frontend/src/stores/dashboard.ts`
- [x] T011 [P] Create utility functions (formatDecimal, formatPercent, formatCurrency, formatDate, regimeColorMap, sentimentColorMap, statusColorMap, cn helper) in `frontend/src/lib/utils.ts`
- [x] T012 Create global CSS with Tailwind base, dark theme variables, and custom scrollbar styling in `frontend/src/styles/globals.css`
- [x] T013 [P] Create DashboardLayout component with responsive grid layout for panels in `frontend/src/components/layout/DashboardLayout.tsx`
- [x] T014 [P] Create Header component with logo, connection status, and pipeline trigger area in `frontend/src/components/layout/Header.tsx`
- [x] T015 [P] Create ConnectionStatus component with health polling and error banner in `frontend/src/components/layout/ConnectionStatus.tsx`
- [x] T016 [P] Create useHealth hook with 30s polling in `frontend/src/api/hooks/useHealth.ts`
- [x] T017 Create App.tsx with QueryClientProvider, Zustand provider, and DashboardLayout in `frontend/src/App.tsx`
- [x] T018 Create main.tsx entry point importing globals.css and rendering App in `frontend/src/main.tsx`

### Backend Tests (TDD — write BEFORE implementation, must FAIL first)

- [x] T019 [P] Write pytest tests for GET /api/llm/status endpoint (200 with data, 200 with null fields) in `tests/unit/test_api_llm.py`
- [x] T020 [P] Write pytest tests for GET /api/pipeline/last-cycle endpoint (200 with stages, 200 empty) in `tests/unit/test_api_pipeline.py`

### Backend Additions

- [x] T021 [P] Create LLM response Pydantic schemas (CBClassificationResponse, SentimentDetailResponse, SelfConsistencyResponse, ConfidenceModulationResponse, LLMStatusResponse) in `src/api/schemas/llm.py`
- [x] T022 [P] Create pipeline stage Pydantic schemas (PipelineStageResponse, PipelineCycleResponse) in `src/api/schemas/pipeline.py`
- [x] T023 [P] Implement GET /api/llm/status router returning last LLM cycle results in `src/api/routers/llm.py`
- [x] T024 [P] Implement GET /api/pipeline/last-cycle endpoint returning stage breakdown in `src/api/routers/pipeline.py`
- [x] T025 Register llm and pipeline routers in `src/api/app.py`
- [x] T026 Store last LLM cycle results (`_last_llm_status`) and last pipeline cycle report (`_last_cycle_report`) with per-stage timing/status/outputs on PipelineOrchestrator in `src/pipeline/orchestrator.py`

**Checkpoint**: Foundation ready — frontend runs with dark layout, health check works, backend exposes new endpoints, backend tests pass

---

## Phase 3: User Story 1 — Dashboard Overview with Portfolio & Signals (Priority: P1) 🎯 MVP

**Goal**: Single-screen command center showing portfolio status, active signals, and current market regime

**Independent Test**: Load dashboard at `http://localhost:5173`, verify portfolio balance/NAV/drawdown, signal list with direction/confidence/entry/SL/TP, and regime badge are visible and auto-updating

### Implementation for User Story 1

- [x] T027 [P] [US1] Create usePortfolio hook with 10s polling in `frontend/src/api/hooks/usePortfolio.ts`
- [x] T028 [P] [US1] Create useSignals hook with 10s polling in `frontend/src/api/hooks/useSignals.ts`
- [x] T029 [P] [US1] Create useRegime hook with 30s polling in `frontend/src/api/hooks/useRegime.ts`
- [x] T030 [P] [US1] Create PortfolioCard component displaying balance, NAV, unrealized P&L, drawdown %, max drawdown, open trades, CPPI multiplier in `frontend/src/components/portfolio/PortfolioCard.tsx`
- [x] T031 [P] [US1] Create PortfolioMetrics component with formatted KPI tiles in `frontend/src/components/portfolio/PortfolioMetrics.tsx`
- [x] T032 [P] [US1] Create SignalList component rendering signal cards with empty state in `frontend/src/components/signals/SignalList.tsx`
- [x] T033 [P] [US1] Create SignalCard component showing direction arrow, entry/SL/TP, confidence bar, strategy badge, status pill in `frontend/src/components/signals/SignalCard.tsx`
- [x] T034 [US1] Create SignalDetail expandable component showing component scores (technical, macro, sentiment, cross-asset, meta-label, LLM) and R:R ratio in `frontend/src/components/signals/SignalDetail.tsx`
- [x] T035 [P] [US1] Create RegimeIndicator component with regime label, confidence bar, ADX value, detector agreement icon in `frontend/src/components/regime/RegimeIndicator.tsx`
- [x] T036 [P] [US1] Create RegimeBadge component with color-coded regime chip (green=TRENDING, blue=RANGING, red=VOLATILE, gray=UNCERTAIN) in `frontend/src/components/regime/RegimeBadge.tsx`
- [x] T037 [US1] Wire PortfolioCard, SignalList, RegimeIndicator into DashboardLayout grid in `frontend/src/components/layout/DashboardLayout.tsx`

**Checkpoint**: Dashboard loads with live portfolio, signals, and regime data — MVP is functional

---

## Phase 4: User Story 2 — Price Charts with Technical Indicators (Priority: P2)

**Goal**: Interactive candlestick chart with timeframe switching and toggleable technical indicator overlays

**Independent Test**: Load chart view, switch between H1/H4/D timeframes, toggle Bollinger Bands/RSI/MACD/EMA overlays, verify signal levels appear as horizontal lines

### Implementation for User Story 2

- [x] T038 [P] [US2] Create useCandles hook with timeframe param and 30s polling in `frontend/src/api/hooks/useCandles.ts`
- [x] T039 [P] [US2] Create useIndicators hook with 30s polling in `frontend/src/api/hooks/useIndicators.ts`
- [x] T040 [US2] Create PriceChart component integrating TradingView Lightweight Charts (candlestick series, crosshair, zoom/pan, responsive resize) in `frontend/src/components/chart/PriceChart.tsx`
- [x] T041 [P] [US2] Create TimeframeSelector component with H1/H4/D toggle buttons in `frontend/src/components/chart/TimeframeSelector.tsx`
- [x] T042 [P] [US2] Create IndicatorToggles component with checkboxes for BB, EMA50, EMA200, RSI, MACD, Stochastic, ADX in `frontend/src/components/chart/IndicatorToggles.tsx`
- [x] T043 [US2] Create SignalOverlay component drawing entry/SL/TP horizontal price lines on chart in `frontend/src/components/chart/SignalOverlay.tsx`
- [x] T044 [US2] Integrate chart components (PriceChart, TimeframeSelector, IndicatorToggles, SignalOverlay) into DashboardLayout in `frontend/src/components/layout/DashboardLayout.tsx`

**Checkpoint**: Interactive chart renders with real candle data, timeframe switching, and indicator overlays

---

## Phase 5: User Story 3 — Macro Data & Economic Calendar (Priority: P3)

**Goal**: Macro-economic context panel, economic calendar with impact filtering, and news feed with sentiment scores

**Independent Test**: Load macro section, verify interest rates/CPI/GDP values, calendar events for current week with impact filters, and news headlines with sentiment labels

### Implementation for User Story 3

- [x] T045 [P] [US3] Create useMacro hook with 60s polling in `frontend/src/api/hooks/useMacro.ts`
- [x] T046 [P] [US3] Create useCalendar hook (DB + live) with 300s polling in `frontend/src/api/hooks/useCalendar.ts`
- [x] T047 [P] [US3] Create useNews hook with 60s polling in `frontend/src/api/hooks/useNews.ts`
- [x] T048 [P] [US3] Create MacroContext component displaying Fed rate, ECB rate, differential, US/EU CPI, US/EU GDP in a data grid in `frontend/src/components/macro/MacroContext.tsx`
- [x] T049 [US3] Create CalendarTable component with sortable columns (time, country, event, impact, forecast, previous, actual) and impact-level color coding in `frontend/src/components/macro/CalendarTable.tsx`
- [x] T050 [P] [US3] Create CalendarFilters component with High/Medium/Low toggle filters in `frontend/src/components/macro/CalendarFilters.tsx`
- [x] T051 [US3] Create NewsFeed component with headline, source, time, sentiment score bar, and bullish/bearish/neutral label in `frontend/src/components/macro/NewsFeed.tsx`
- [x] T052 [US3] Wire MacroContext, CalendarTable, CalendarFilters, NewsFeed into DashboardLayout in `frontend/src/components/layout/DashboardLayout.tsx`

**Checkpoint**: Macro panel, calendar with filters, and news feed with sentiment are functional

---

## Phase 6: User Story 6 — LLM Intelligence Pipeline Visibility (Priority: P3)

**Goal**: Full visibility into LLM pipeline: CB classification, per-headline FinBERT sentiment, self-consistency check, and confidence modulation breakdown

**Independent Test**: Trigger pipeline with headlines available, verify LLM panel shows CB label/score, individual headline sentiments, consistency agreement, and confidence adjustment delta

### Implementation for User Story 6

- [x] T053 [P] [US6] Create useLLM hook (on-demand fetch, refreshes after pipeline trigger) in `frontend/src/api/hooks/useLLM.ts`
- [x] T054 [US6] Create LLMPanel container component composing CB, FinBERT, consistency, and modulation sub-panels with unavailable/skipped states in `frontend/src/components/llm/LLMPanel.tsx`
- [x] T055 [P] [US6] Create CBClassification component showing label badge (hawkish/dovish/neutral), score gauge (-1 to +1), confidence, and per-sentence breakdown table in `frontend/src/components/llm/CBClassification.tsx`
- [x] T056 [P] [US6] Create FinBERTBreakdown component listing each headline with score bar, label badge, and aggregate average in `frontend/src/components/llm/FinBERTBreakdown.tsx`
- [x] T057 [P] [US6] Create SelfConsistency component showing n_runs, agreement %, majority label, pass/fail badge in `frontend/src/components/llm/SelfConsistency.tsx`
- [x] T058 [P] [US6] Create ConfidenceModulation component showing base→final confidence bar, adjustment delta, and contribution breakdown (CB 40%, sentiment 30%, consistency 30%) with skip reason display in `frontend/src/components/llm/ConfidenceModulation.tsx`
- [x] T059 [US6] Wire LLMPanel into DashboardLayout in `frontend/src/components/layout/DashboardLayout.tsx`

**Checkpoint**: LLM intelligence panel shows full AI reasoning chain with all sub-components

---

## Phase 7: User Story 4 — Sentiment & Cross-Asset Intelligence (Priority: P4)

**Goal**: Consolidated view of sentiment data (news sentiment, COT positioning) and cross-asset indicators

**Independent Test**: Load sentiment panel, verify news sentiment score/label, COT net speculative + 52w percentile, DXY, US10Y, DE10Y, gold, S&P 500, STOXX 600 values

### Implementation for User Story 4

- [x] T060 [P] [US4] Create useSentiment hook with 60s polling in `frontend/src/api/hooks/useSentiment.ts`
- [x] T061 [P] [US4] Create useCOT hook with 60s polling in `frontend/src/api/hooks/useCOT.ts`
- [x] T062 [P] [US4] Create useCrossAsset hook with 60s polling in `frontend/src/api/hooks/useCrossAsset.ts`
- [x] T063 [P] [US4] Create SentimentPanel component showing news sentiment average with label, COT net speculative, COT 52w percentile with extreme-positioning warning (>90th/<10th) in `frontend/src/components/sentiment/SentimentPanel.tsx`
- [x] T064 [P] [US4] Create COTGauge component with net speculative position and 52-week percentile bar in `frontend/src/components/sentiment/COTGauge.tsx`
- [x] T065 [P] [US4] Create CrossAssetGrid component displaying DXY, US10Y, DE10Y, XAU/USD, S&P500 MTD, STOXX600 MTD in a responsive grid with change indicators in `frontend/src/components/sentiment/CrossAssetGrid.tsx`
- [x] T066 [US4] Wire SentimentPanel, COTGauge, CrossAssetGrid into DashboardLayout in `frontend/src/components/layout/DashboardLayout.tsx`

**Checkpoint**: Sentiment and cross-asset intelligence panels are functional with live data

---

## Phase 8: User Story 7 — Full Pipeline Flow Visualization (Priority: P4)

**Goal**: Complete pipeline flow visualization showing all 7 stages with status, timing, outputs, and filter reasons

**Independent Test**: Trigger pipeline, verify flow panel shows each stage (Data Ingestion → Regime → Strategy Selection → Signal Gen → Meta-Labeling → LLM Modulation → Position Sizing) with status/timing/outputs

### Implementation for User Story 7

- [x] T067 [P] [US7] Create usePipeline hook (on-demand fetch, refreshes after pipeline trigger) in `frontend/src/api/hooks/usePipeline.ts`
- [x] T068 [US7] Create PipelineFlow container component rendering 7 stages as a vertical flow with connecting lines and status icons (check/filter/skip/error) in `frontend/src/components/pipeline/PipelineFlow.tsx`
- [x] T069 [P] [US7] Create PipelineStage component showing stage name, status badge, duration, expandable outputs dict, and filter reason in `frontend/src/components/pipeline/PipelineStage.tsx`
- [x] T070 [P] [US7] Create StrategySelection component showing active strategies and excluded strategies with regime mismatch reasons in `frontend/src/components/pipeline/StrategySelection.tsx`
- [x] T071 [P] [US7] Create MetaLabelResult component showing P(profit) score, threshold, and pass/filter result in `frontend/src/components/pipeline/MetaLabelResult.tsx`
- [x] T072 [P] [US7] Create PositionSizingBreakdown component showing units, capital %, and 6 sizing layers applied in `frontend/src/components/pipeline/PositionSizingBreakdown.tsx`
- [x] T073 [US7] Wire PipelineFlow into DashboardLayout in `frontend/src/components/layout/DashboardLayout.tsx`

**Checkpoint**: Full pipeline flow visualization renders with real stage data

---

## Phase 9: User Story 5 — Strategy Configuration & Pipeline Control (Priority: P5)

**Goal**: View strategy configs, trust weights, trigger pipeline manually, approve/reject signals

**Independent Test**: View strategy configs, trigger pipeline run, approve or reject a signal, verify status updates

### Implementation for User Story 5

- [x] T074 [P] [US5] Create useStrategies hook in `frontend/src/api/hooks/useStrategies.ts`
- [x] T075 [P] [US5] Create useTrustWeights hook in `frontend/src/api/hooks/useTrustWeights.ts`
- [x] T076 [P] [US5] Create StrategyList component showing each strategy's name, regime filter, min R:R, and activation status based on current regime in `frontend/src/components/strategies/StrategyList.tsx`
- [x] T077 [P] [US5] Create TrustWeights component displaying technical/macro/cross-asset/sentiment weight bars with percentages in `frontend/src/components/strategies/TrustWeights.tsx`
- [x] T078 [US5] Create PipelineTrigger component with run button, loading state, and result display (signals count, duration) in `frontend/src/components/pipeline/PipelineTrigger.tsx`
- [x] T079 [US5] Create SignalActions component with Approve/Reject buttons calling POST /api/signals/{id}/approve and /reject in `frontend/src/components/signals/SignalActions.tsx`
- [x] T080 [US5] Wire StrategyList, TrustWeights, PipelineTrigger, SignalActions into DashboardLayout and relevant parent components in `frontend/src/components/layout/DashboardLayout.tsx`

**Checkpoint**: Full command center operational — user can view, control, and act on all system data

---

## Phase 10: Polish & Cross-Cutting Concerns

**Purpose**: Responsive design, empty states, error handling, loading skeletons, and validation

- [x] T081 Responsive layout adjustments for 768px+ viewports with collapsible panels in `frontend/src/components/layout/DashboardLayout.tsx`
- [x] T082 [P] Add empty state messages for all data panels (signals, calendar, news, LLM, pipeline) in respective component files
- [x] T083 [P] Implement error boundary with retry and connection error banner in `frontend/src/components/layout/ConnectionStatus.tsx`
- [x] T084 [P] Add loading skeleton states for all data panels using shadcn/ui Skeleton component
- [x] T085 [P] Add pipeline-running disabled state to PipelineTrigger button in `frontend/src/components/pipeline/PipelineTrigger.tsx`
- [x] T086 Run TypeScript type-check (`npm run typecheck` — `tsc --noEmit`)
- [x] T087 Run ESLint validation (`npm run lint`)
- [x] T088 Run backend tests (`uv run pytest tests/unit/test_api_llm.py tests/unit/test_api_pipeline.py -v`)
- [ ] T089 Run quickstart.md validation: Scenarios 1–5 manual walkthrough (requires running backend — manual step)
- [x] T090 Verify Vite production build succeeds (`npm run build` — outputs to `frontend/dist/`)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion — BLOCKS all user stories
- **User Stories (Phases 3–9)**: All depend on Foundational phase completion
  - US1 (P1) should complete first as MVP
  - US2–US7 can proceed in parallel or in priority order
- **Polish (Phase 10)**: Depends on all user stories being complete

### User Story Dependencies

- **US1 (P1)**: Can start after Phase 2 — No dependencies on other stories
- **US2 (P2)**: Can start after Phase 2 — Independent (uses own hooks/components)
- **US3 (P3)**: Can start after Phase 2 — Independent
- **US6 (P3)**: Can start after Phase 2 — Requires backend T026 (LLM + pipeline storage on orchestrator)
- **US4 (P4)**: Can start after Phase 2 — Independent
- **US7 (P4)**: Can start after Phase 2 — Requires backend T026 (pipeline cycle report storage)
- **US5 (P5)**: Can start after Phase 2 — Integrates with US1 (SignalActions attaches to SignalCard) and US7 (PipelineTrigger refreshes pipeline data)

### Within Each User Story

- Hooks before components (data layer first)
- Container components after leaf components
- Wire into DashboardLayout last
- All [P] tasks within a story can run in parallel

### Parallel Opportunities

- T003, T004, T005, T006, T007 can all run in parallel (Phase 1)
- T009, T010, T011, T013, T014, T015, T016 can run in parallel (Phase 2 frontend)
- T019, T020 can run in parallel (Phase 2 backend tests)
- T021, T022, T023, T024 can run in parallel (Phase 2 backend implementation)
- All hooks within a story can be created in parallel
- All leaf components within a story can be created in parallel
- US1 through US4 + US6 can be worked on in parallel by different developers

---

## Parallel Example: User Story 1

```bash
# Launch all hooks for US1 together:
Task: "Create usePortfolio hook in frontend/src/api/hooks/usePortfolio.ts"
Task: "Create useSignals hook in frontend/src/api/hooks/useSignals.ts"
Task: "Create useRegime hook in frontend/src/api/hooks/useRegime.ts"

# Launch all leaf components for US1 together:
Task: "Create PortfolioCard in frontend/src/components/portfolio/PortfolioCard.tsx"
Task: "Create PortfolioMetrics in frontend/src/components/portfolio/PortfolioMetrics.tsx"
Task: "Create SignalList in frontend/src/components/signals/SignalList.tsx"
Task: "Create SignalCard in frontend/src/components/signals/SignalCard.tsx"
Task: "Create RegimeIndicator in frontend/src/components/regime/RegimeIndicator.tsx"
Task: "Create RegimeBadge in frontend/src/components/regime/RegimeBadge.tsx"

# Then sequential (depends on above):
Task: "Create SignalDetail in frontend/src/components/signals/SignalDetail.tsx"
Task: "Wire US1 components into DashboardLayout"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001–T007)
2. Complete Phase 2: Foundational (T008–T026)
3. Complete Phase 3: User Story 1 (T027–T037)
4. **STOP and VALIDATE**: Open `http://localhost:5173`, verify portfolio/signals/regime data displays
5. Deploy/demo if ready

### Incremental Delivery

1. Setup + Foundational → Framework running with dark layout
2. Add US1 → Portfolio, signals, regime → **MVP!**
3. Add US2 → Price charts with indicators
4. Add US3 + US6 → Macro/calendar + LLM intelligence
5. Add US4 + US7 → Sentiment/cross-asset + pipeline flow
6. Add US5 → Strategy config + pipeline control → **Full command center!**
7. Polish → Responsive, empty states, error handling

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: US1 (portfolio/signals/regime)
   - Developer B: US2 (charts)
   - Developer C: US3 + US6 (macro + LLM)
3. After first batch:
   - Developer A: US5 (strategy control)
   - Developer B: US4 (sentiment/cross-asset)
   - Developer C: US7 (pipeline flow)
4. All: Polish phase

---

## Notes

- [P] tasks = different files, no dependencies on incomplete tasks
- [Story] label maps task to specific user story for traceability
- Each user story is independently completable and testable
- Commit after each task or logical group using scope `frontend` for frontend tasks (e.g., `feat(frontend): add portfolio card component`)
- Stop at any checkpoint to validate story independently
- Backend tasks (T019–T026) can run in parallel with frontend foundation tasks
- All polling intervals are configurable via VITE_ environment variables
- **SSE deferred**: The existing `/api/stream` SSE endpoint can be integrated post-MVP to push pipeline completion notifications; polling is sufficient for initial delivery
- Total tasks: 90 (7 setup, 19 foundational, 11 US1, 7 US2, 8 US3, 7 US6, 7 US4, 7 US7, 7 US5, 10 polish)
