# Implementation Plan: APEX Platform API

**Branch**: `004-platform-api` | **Date**: 2026-03-05 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/004-platform-api/spec.md`

## Summary

Expose the full APEX analysis pipeline as a REST API with real-time SSE push, enabling a frontend to display portfolio status, signals, trades, market data, macro/sentiment context, cross-asset data, strategy configuration, and backtest results. Price data sourced from Twelve Data REST API with smart polling. No Redis required — in-process event bus with SSE fan-out.

## Technical Context

**Language/Version**: Python 3.12+
**Primary Dependencies**: FastAPI ≥0.135.0, uvicorn ≥0.34.0, twelvedata ≥1.2.28, APScheduler 3.11.x (existing), SQLAlchemy 2.x (existing), Pydantic v2 (existing), httpx (existing)
**Storage**: PostgreSQL 16+ (existing, via SQLAlchemy ORM + Alembic migrations)
**Testing**: pytest + pytest-cov + httpx (TestClient)
**Target Platform**: Linux server (Docker container, single process)
**Project Type**: web-service (API layer over existing CLI platform)
**Performance Goals**: <500ms p95 for REST endpoints, <2s for SSE event delivery
**Constraints**: Twelve Data free tier (8 credits/min, 800 credits/day), single process (no Redis), CORS for frontend on different origin
**Scale/Scope**: 1-5 concurrent frontend clients, single pair (EUR/USD), ~27 REST endpoints + 1 SSE stream

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | Status | Notes |
|---|-----------|--------|-------|
| I | Hybrid Architecture | PASS | API layer is pure read/write; no LLM logic added. Existing deterministic core untouched. |
| II | Portfolio-First Design | PASS | API reads existing strategies via orchestrator; no cross-strategy coupling introduced. |
| III | Test-First Development | PASS | TDD mandatory — contract tests for each endpoint, integration tests with TestClient. |
| IV | Clean Code & SRP | PASS | One router per domain, one schema module per domain. File < 500 lines enforced. |
| V | Expert Agent Domains | PASS* | `src/api/` is a cross-cutting interface layer (same as `src/cli/`), not a new agent domain. It imports from existing domains via their public interfaces. See Complexity Tracking. |
| VI | Data Integrity | PASS | API is read-only for historical data; no backtest bias risk. Signal mutations use existing repository functions. |
| VII | Observability | PASS | Structured JSON logging for all API requests. SSE events logged at INFO level. |
| VIII | Config Over Code | PASS | API host/port/CORS origins/Twelve Data key all in config (env vars + YAML). |
| IX | Incremental Delivery | PASS | Phased: P1 endpoints first (portfolio, signals, stream, trigger), then P2 (data, macro), then P3 (backtest, config). |
| X | Security | PASS | Twelve Data API key in env var. No auth for v1 (private network assumption per spec). |

## Project Structure

### Documentation (this feature)

```text
specs/004-platform-api/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
│   └── api.md           # REST API contract (all endpoints)
└── tasks.md             # Phase 2 output (/speckit.tasks command)
```

### Source Code (repository root)

```text
src/
├── api/                     # NEW: FastAPI application
│   ├── __init__.py
│   ├── app.py               # App factory, lifespan (scheduler + event bus)
│   ├── deps.py              # Dependency injection (Settings, DB session, orchestrator)
│   ├── events.py            # EventBus + SSEConnectionManager
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── health.py        # GET /api/health
│   │   ├── portfolio.py     # GET /api/portfolio/status
│   │   ├── signals.py       # GET/POST /api/signals/*
│   │   ├── trades.py        # GET /api/trades/*
│   │   ├── market.py        # GET /api/market/* (candles, indicators, regime)
│   │   ├── macro.py         # GET /api/macro/* (rates, calendar, news, cot, sentiment)
│   │   ├── cross_asset.py   # GET /api/cross-asset/*
│   │   ├── backtest.py      # POST /api/backtest/*
│   │   ├── config.py        # GET /api/config/* (strategies, trust weights)
│   │   ├── pipeline.py      # POST /api/pipeline/trigger
│   │   └── stream.py        # GET /api/stream (SSE)
│   └── schemas/
│       ├── __init__.py
│       ├── common.py        # PaginatedResponse, ErrorResponse, pagination params
│       ├── portfolio.py     # PortfolioStatusResponse
│       ├── signals.py       # SignalResponse, SignalListResponse, SignalActionRequest
│       ├── trades.py        # TradeResponse, TradeListResponse
│       ├── market.py        # CandleResponse, IndicatorResponse, RegimeResponse
│       ├── macro.py         # MacroResponse, CalendarResponse, NewsResponse, COTResponse, SentimentResponse
│       ├── cross_asset.py   # CrossAssetResponse
│       ├── backtest.py      # BacktestRequest, BacktestResultResponse
│       ├── config.py        # StrategyConfigResponse, TrustWeightsResponse
│       └── stream.py        # SSEEvent types
├── clients/
│   └── twelve_data.py       # NEW: Twelve Data REST client with rate limiting
├── config/
│   └── settings.py          # MODIFIED: Add ApiSettings, TwelveDataSettings
├── pipeline/
│   └── orchestrator.py      # MODIFIED: Expose event hooks for API event bus
...existing modules unchanged...

tests/
├── unit/
│   └── api/                 # NEW: Router + schema unit tests
├── integration/
│   └── api/                 # NEW: Full endpoint integration tests with TestClient
└── contract/
    └── api/                 # NEW: Contract tests validating response shapes
```

**Structure Decision**: Single project (Option 1 extended). The API module (`src/api/`) sits alongside the existing `src/cli/` as an alternative interface layer. Both share the same pipeline orchestrator, repository, and config. No separate backend/frontend split needed — this is API-only (frontend is a separate feature).

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| `src/api/` as new top-level module (Principle V: Expert Agent Domains) | API is a cross-cutting interface layer, same role as `src/cli/`. It imports from existing agent domains via their public protocols/repositories — it does not own any domain logic. | Putting API routes inside `src/cli/` would violate SRP (CLI and HTTP are different transport mechanisms). A separate `src/api/` module with clear dependency direction (api → pipeline → agents) is the cleanest approach. |
