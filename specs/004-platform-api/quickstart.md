# Quickstart: APEX Platform API

**Feature**: 004-platform-api | **Date**: 2026-03-05

## Prerequisites

- Python 3.12+
- PostgreSQL 16+ running (or via Docker)
- Environment variables configured (see `.env.example`)
- Existing APEX pipeline working (`apex run --once --demo` succeeds)

## New Dependencies

Add to `pyproject.toml`:
```toml
"fastapi>=0.135.0",
"uvicorn[standard]>=0.34.0",
"twelvedata>=1.2.28",
```

Install:
```bash
uv sync
```

## Running the API

### Development
```bash
# Start API server (includes scheduler)
uvicorn src.api.app:create_app --factory --reload --host 0.0.0.0 --port 8000
```

### Docker
```bash
# Build and run with docker-compose
docker compose -f config/docker-compose.yaml up --build
```

The Dockerfile CMD will be updated to start uvicorn instead of the CLI scheduler.

## Quick Verification

```bash
# Health check
curl http://localhost:8000/api/health

# Portfolio status
curl http://localhost:8000/api/portfolio/status

# List signals
curl http://localhost:8000/api/signals

# SSE stream (stays open)
curl -N http://localhost:8000/api/stream

# Trigger analysis cycle
curl -X POST http://localhost:8000/api/pipeline/trigger

# View regime
curl http://localhost:8000/api/market/regime

# View macro context
curl http://localhost:8000/api/macro/context

# View cross-asset data
curl http://localhost:8000/api/cross-asset

# Run backtest
curl -X POST http://localhost:8000/api/backtest/run \
  -H "Content-Type: application/json" \
  -d '{"strategies": ["A"]}'
```

## Configuration

New environment variables:
```bash
# API Server
API_HOST=0.0.0.0          # Default: 0.0.0.0
API_PORT=8000              # Default: 8000
CORS_ORIGINS=http://localhost:3000  # Comma-separated allowed origins

# Twelve Data (for real-time price polling)
TWELVE_DATA_API_KEY=your_key_here
TWELVE_DATA_POLL_INTERVAL=8        # Seconds between polls (default: 8)
TWELVE_DATA_DAILY_LIMIT=800        # Credit limit (default: 800)
```

## Architecture Overview

```
Browser/Frontend
    ↓ HTTP REST + SSE
FastAPI (src/api/)
    ├── Routers (portfolio, signals, trades, market, macro, cross_asset, backtest, config, pipeline, stream)
    ├── EventBus (in-process pub/sub)
    ├── TwelveDataPoller (smart polling → price events)
    └── Dependencies (Settings, DB Session, Orchestrator)
         ↓
Existing Pipeline (src/pipeline/)
    ├── PipelineOrchestrator (run_cycle, get_status, persist_signals)
    ├── DataPipeline (build_snapshot)
    ├── SignalGenerator (3 strategies)
    └── APScheduler (4H candle-close triggers → EventBus)
         ↓
PostgreSQL (existing 17 tables)
```

## Key Design Decisions

1. **No new DB tables**: API reads/writes existing models via repository functions
2. **Decimal as strings**: All monetary/score values serialized as strings in JSON
3. **SSE not WebSocket**: Server→client push only, auto-reconnect, simpler
4. **In-process EventBus**: asyncio.Queue per client, no Redis needed
5. **Twelve Data polling**: Smart polling only when SSE clients active, 8s interval
6. **CLI still works**: `apex run`, `apex status` etc. continue to work alongside the API
