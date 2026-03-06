# Research: APEX Command Center Dashboard

## Decision 1: Frontend Framework

**Decision**: React 19 + TypeScript + Vite 6

**Rationale**: React has the largest ecosystem for financial dashboard components. Vite provides sub-second HMR and optimized builds. React 19 compiler eliminates manual memoization. No SSR/SSG needed for a single-user dashboard, so Next.js overhead is unnecessary.

**Alternatives considered**:
- Next.js 15: SSR adds complexity without benefit for single-user SPA
- Vue 3 + Vite: Smaller ecosystem for financial charting libraries
- SvelteKit: Excellent DX but fewer trading-specific component libraries

## Decision 2: Financial Charting Library

**Decision**: TradingView Lightweight Charts v5

**Rationale**: Purpose-built for financial charting (45KB gzipped). Native candlestick, line, area, histogram series. Community-maintained plugins for 70+ technical indicators. Built-in crosshair, zoom, pan. MIT licensed and free.

**Alternatives considered**:
- Apache ECharts: General-purpose, larger bundle, weaker financial specialization
- Recharts: Lacks candlestick/financial chart primitives
- HighCharts Stock: Commercial license, expensive
- D3.js: Too low-level, would require building chart primitives from scratch

## Decision 3: UI Component Library

**Decision**: shadcn/ui + Tailwind CSS 4

**Rationale**: shadcn/ui provides copy-paste components (not a dependency) that are fully customizable. Excellent dark mode support. Tailwind CSS 4 (latest) enables rapid styling with design tokens. Minimal bundle impact since components are tree-shaken.

**Alternatives considered**:
- Ant Design: Heavy bundle (500KB+), enterprise-focused, poor dark mode defaults
- Material UI: Large bundle, opinionated Google design language doesn't fit trading aesthetic
- Chakra UI: Good but less mature dark theme ecosystem than shadcn/ui

## Decision 4: Data Fetching Strategy

**Decision**: TanStack Query v5 (React Query)

**Rationale**: Built-in polling (`refetchInterval`), stale-while-revalidate, background refetching, devtools for cache debugging. Perfect for dashboard pattern where multiple independent data sources refresh at different intervals.

**Alternatives considered**:
- SWR: Lighter but lacks built-in devtools and garbage collection
- Native fetch + useEffect: No caching, no deduplication, manual retry logic
- RTK Query: Requires Redux Toolkit, over-engineered for this use case

## Decision 5: State Management

**Decision**: Zustand v5

**Rationale**: 3KB, minimal boilerplate. Dashboard UI state (selected timeframe, visible indicators, panel collapse state) is simple and doesn't need Redux's action/reducer ceremony. Zustand's store slices pattern scales if needed.

**Alternatives considered**:
- Redux Toolkit: Overkill for UI-only state (data is in TanStack Query cache)
- Jotai: Atomic model adds complexity for no benefit here
- React Context: Performance issues with frequent updates (chart crosshair)

## Decision 6: Exposing LLM Pipeline Data

**Decision**: Store last cycle's LLM results in orchestrator memory + new `/api/llm/status` endpoint

**Rationale**: The LLM orchestrator already computes CB classification, FinBERT sentiment, self-consistency, and confidence modulation. Currently this data is only logged. We'll store the last result dict on the orchestrator instance and expose it via a new GET endpoint. No DB persistence needed — only the most recent cycle matters for the dashboard.

**Alternatives considered**:
- Persist LLM results to DB: Over-engineered, would need new ORM models for transient data
- Parse structured logs: Fragile, requires log format coupling
- WebSocket push: SSE endpoint already exists, polling is simpler

## Decision 7: Pipeline Stage Tracking

**Decision**: Add `last_cycle_report` dict to PipelineOrchestrator, expose via `/api/pipeline/last-cycle`

**Rationale**: Each pipeline stage (data ingestion, regime detection, strategy selection, signal generation, meta-labeling, LLM modulation, position sizing) already logs its results. We'll collect these into a structured dict during `run_cycle()` and expose it. The report includes: stage name, status (passed/filtered/skipped), duration, key outputs, and filter reasons.

**Alternatives considered**:
- OpenTelemetry spans: Too heavyweight for a single-user dashboard
- DB pipeline_runs table: Over-engineered for "show me the last run"

## Decision 8: Real-Time Updates

**Decision**: TanStack Query polling with configurable intervals per data type

**Rationale**: Different data types need different refresh rates. Portfolio/signals: 10s. Regime/indicators: 30s. Macro/calendar: 60s. LLM/pipeline: on-demand. The existing SSE `/api/stream` endpoint can optionally be used for push notifications of pipeline completions.

**Polling intervals**:
- Portfolio status: 10 seconds
- Signals list: 10 seconds
- Market regime: 30 seconds
- Candles/indicators: 30 seconds
- Macro context: 60 seconds
- Calendar (live): 300 seconds (5 min, matching ForexFactory cache)
- News: 60 seconds
- Sentiment/COT: 60 seconds
- Cross-asset: 60 seconds
- LLM status: On demand (after pipeline trigger)
- Pipeline last cycle: On demand
- Health: 30 seconds
