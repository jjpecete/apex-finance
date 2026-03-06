# Implementation Plan: APEX Command Center Dashboard

**Branch**: `005-command-center-dashboard` | **Date**: 2026-03-05 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/specs/005-command-center-dashboard/spec.md`

## Summary

Build a modern, dark-themed trading command center dashboard that consumes the existing APEX REST API (25+ endpoints) and displays all platform data: portfolio status, signals, price charts with technical indicators, macro context, economic calendar, news with FinBERT sentiment, COT/cross-asset data, LLM pipeline intelligence (CB classification, per-headline sentiment, self-consistency, confidence modulation), and full pipeline flow visualization. The frontend is a single-page application with real-time updates via SSE/polling, built with React 19 + TypeScript + Vite, using TradingView Lightweight Charts for financial charting and shadcn/ui + Tailwind for the UI. New backend API endpoints are needed to expose LLM pipeline internals and pipeline stage status.

## Technical Context

**Language/Version**: TypeScript 5.x + React 19 (frontend), Python 3.12+ (backend additions)
**Primary Dependencies**: React 19, Vite 6, TradingView Lightweight Charts, shadcn/ui, Tailwind CSS 4, TanStack Query, Zustand, Lucide Icons
**Storage**: N/A (frontend reads from existing PostgreSQL via REST API)
**Testing**: Vitest + React Testing Library (frontend), pytest (backend additions)
**Target Platform**: Modern browsers (Chrome, Firefox, Safari, Edge — desktop 1280px+)
**Project Type**: Web application (SPA frontend + existing FastAPI backend)
**Performance Goals**: Initial load < 3s, chart render < 2s, data refresh < 5s
**Constraints**: Single-user (no auth), dark theme mandatory, responsive 768px+
**Scale/Scope**: 1 user, ~10 views/panels, ~30 API endpoints consumed

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Hybrid Architecture | PASS | Frontend is read-only display; no quantitative logic in JS |
| II. Portfolio-First Design | PASS | Dashboard displays but does not modify strategy logic |
| III. Test-First Development | PASS | pytest for new backend endpoints (mandatory TDD). Frontend display components exempt — presentation-only React components are not deterministic calculations; Vitest + RTL available for integration tests post-implementation. |
| IV. Clean Code & SRP | PASS | Component-per-panel architecture; files < 500 lines |
| V. Expert Agent Domains | PASS | Frontend is a new domain; backend additions stay in `src/api/` |
| VI. Data Integrity | N/A | Frontend is display-only, no backtesting logic |
| VII. Observability & Audit Trail | PASS | New endpoints expose LLM pipeline audit data already logged |
| VIII. Configuration Over Code | PASS | API base URL, polling intervals in env/config |
| IX. Incremental Delivery | PASS | 7 user stories map to incremental phases |
| X. Security & Secrets | PASS | No secrets in frontend; API keys remain server-side only |

**Gate result: PASS** — no violations.

## Project Structure

### Documentation (this feature)

```text
specs/005-command-center-dashboard/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (new API endpoints)
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
# Backend additions (existing structure, minimal changes)
src/
├── api/
│   └── routers/
│       ├── llm.py              # NEW: /api/llm/* endpoints
│       └── pipeline.py         # MODIFIED: add /api/pipeline/last-cycle
├── api/
│   └── schemas/
│       ├── llm.py              # NEW: LLM response schemas
│       └── pipeline.py         # NEW: Pipeline stage schemas

# Frontend (new directory at repo root)
frontend/
├── index.html
├── vite.config.ts
├── tsconfig.json
├── tailwind.config.ts
├── package.json
├── src/
│   ├── main.tsx
│   ├── App.tsx
│   ├── api/                    # API client layer
│   │   ├── client.ts           # Axios/fetch base config
│   │   ├── hooks/              # TanStack Query hooks
│   │   │   ├── usePortfolio.ts
│   │   │   ├── useSignals.ts
│   │   │   ├── useRegime.ts
│   │   │   ├── useCandles.ts
│   │   │   ├── useIndicators.ts
│   │   │   ├── useMacro.ts
│   │   │   ├── useCalendar.ts
│   │   │   ├── useNews.ts
│   │   │   ├── useSentiment.ts
│   │   │   ├── useCOT.ts
│   │   │   ├── useCrossAsset.ts
│   │   │   ├── useStrategies.ts
│   │   │   ├── useTrustWeights.ts
│   │   │   ├── useLLM.ts
│   │   │   ├── usePipeline.ts
│   │   │   └── useHealth.ts
│   │   └── types.ts            # TypeScript interfaces matching API schemas
│   ├── components/
│   │   ├── ui/                 # shadcn/ui components (button, card, badge, etc.)
│   │   ├── layout/
│   │   │   ├── DashboardLayout.tsx
│   │   │   ├── Header.tsx
│   │   │   └── ConnectionStatus.tsx
│   │   ├── portfolio/
│   │   │   ├── PortfolioCard.tsx
│   │   │   └── PortfolioMetrics.tsx
│   │   ├── signals/
│   │   │   ├── SignalList.tsx
│   │   │   ├── SignalCard.tsx
│   │   │   ├── SignalDetail.tsx
│   │   │   └── SignalActions.tsx
│   │   ├── chart/
│   │   │   ├── PriceChart.tsx
│   │   │   ├── IndicatorToggles.tsx
│   │   │   ├── TimeframeSelector.tsx
│   │   │   └── SignalOverlay.tsx
│   │   ├── regime/
│   │   │   ├── RegimeIndicator.tsx
│   │   │   └── RegimeBadge.tsx
│   │   ├── macro/
│   │   │   ├── MacroContext.tsx
│   │   │   ├── CalendarTable.tsx
│   │   │   ├── CalendarFilters.tsx
│   │   │   └── NewsFeed.tsx
│   │   ├── sentiment/
│   │   │   ├── SentimentPanel.tsx
│   │   │   ├── COTGauge.tsx
│   │   │   └── CrossAssetGrid.tsx
│   │   ├── llm/
│   │   │   ├── LLMPanel.tsx
│   │   │   ├── CBClassification.tsx
│   │   │   ├── FinBERTBreakdown.tsx
│   │   │   ├── SelfConsistency.tsx
│   │   │   └── ConfidenceModulation.tsx
│   │   ├── pipeline/
│   │   │   ├── PipelineFlow.tsx
│   │   │   ├── PipelineStage.tsx
│   │   │   ├── StrategySelection.tsx
│   │   │   ├── MetaLabelResult.tsx
│   │   │   ├── PositionSizingBreakdown.tsx
│   │   │   └── PipelineTrigger.tsx
│   │   └── strategies/
│   │       ├── StrategyList.tsx
│   │       └── TrustWeights.tsx
│   ├── stores/
│   │   └── dashboard.ts        # Zustand store (UI state: timeframe, panel visibility)
│   ├── lib/
│   │   └── utils.ts            # Formatting, color mapping, constants
│   └── styles/
│       └── globals.css         # Tailwind base + dark theme tokens
└── tests/
    ├── components/             # Component tests (RTL + Vitest)
    └── hooks/                  # Hook tests (TanStack Query + MSW mocking)
```

**Structure Decision**: Colocated frontend at `frontend/` in the repo root. Backend exists at `src/` and receives minimal additions (2 new routers, 2 new schema files). The frontend is a standalone SPA served separately from the FastAPI backend — no server-side rendering needed. In production, the frontend can be built to static files and served by any web server or the FastAPI static file middleware.

## New Backend Endpoints Required

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/llm/status` | GET | Last LLM pipeline results: CB classification, FinBERT details, self-consistency, modulation |
| `/api/pipeline/last-cycle` | GET | Full pipeline stage breakdown: each stage with status, timing, outputs, filter reasons |

These endpoints expose data already computed by the orchestrator — they require storing the last cycle's LLM and pipeline results in memory (or DB) rather than only logging them.

## Complexity Tracking

No violations — no complexity tracking needed.
