# Research: APEX Platform API

**Feature**: 004-platform-api | **Date**: 2026-03-05

## R1: SSE Implementation for Real-Time Push

**Decision**: Use FastAPI built-in SSE (`fastapi.sse.EventSourceResponse`) — available since FastAPI 0.135.0.

**Rationale**: Native Pydantic model serialization, automatic keep-alive pings (15s), built-in `Last-Event-ID` header support for reconnection/resume. No external dependency needed.

**Alternatives considered**:
- **sse-starlette 3.2.0**: Community-maintained, works well, but redundant now that FastAPI has native SSE. Would add an unnecessary dependency.
- **WebSocket**: Bidirectional not needed (server → client only). SSE is simpler, auto-reconnects natively in browsers, and works through proxies without upgrade negotiation.
- **Redis Pub/Sub**: Overkill for single-process, 1-5 client scale. Would add infrastructure dependency (Redis container). Revisit only if scaling to multiple API workers.

## R2: In-Process Event Bus

**Decision**: Custom `EventBus` class using `asyncio.Queue` per connected SSE client with a broadcast fan-out pattern.

**Rationale**: ~50 lines of code. Each SSE client gets a dedicated `asyncio.Queue(maxsize=100)`. Pipeline components publish events to the bus, which fans out to all connected queues. Dropped events on full queue (slow consumer) are acceptable — client will get the next one.

**Alternatives considered**:
- **fastapi-events 0.10.x**: Dispatches events *after* response completion (middleware-based). Not suitable for SSE streaming where events must arrive *during* the open connection.
- **aiopubsub**: Viable but unmaintained. The custom approach is trivial and fully under our control.
- **Redis Streams**: Provides persistence and multi-consumer groups. Not needed at current scale. Can migrate later by swapping the EventBus implementation without changing publishers/subscribers.

**Design**:
```
Pipeline/Scheduler → EventBus.publish(event) → fan-out to N client queues
                                                    ↓
SSE endpoint reads from client queue → yield ServerSentEvent → browser
```

**Event types**: `signal.new`, `signal.updated`, `trade.updated`, `regime.changed`, `cycle.started`, `cycle.completed`, `event.detected`, `price.updated`, `portfolio.updated`

## R3: Twelve Data Integration

**Decision**: Use official `twelvedata` Python SDK (v1.2.28) with async wrapping via `asyncio.to_thread()`.

**Rationale**: SDK handles rate limiting, pagination, error handling, and provides `.as_pandas()` for easy data conversion. Sync-only but trivially wrapped for async.

**Alternatives considered**:
- **Direct httpx REST calls**: Full control but would need to re-implement rate limiting, error parsing, and pagination. SDK does this out of the box.
- **yfinance (existing)**: Already used for historical data. However, yfinance has 15-20 min delay for FX, making it unsuitable for "real-time" chart updates. Twelve Data provides 1-min delay on free tier.
- **OANDA streaming**: Requires active account. User wants independent price feed.

**Rate Limit Strategy**:
- Free tier: 8 credits/min, 800 credits/day
- Smart polling: 1 request every ~8 seconds when chart active (stays under 8/min)
- Budget: ~264/day for price polling (when active 8h) + ~90 for pipeline cycles + ~100 on-demand ≈ 454/day
- Idle detection: Stop polling when no SSE clients connected or when chart component sends `pause` signal
- Credit counter: Track daily usage, stop polling at 750/day (safety margin)

**Data mapping** (Twelve Data → existing interfaces):
- `time_series(symbol="EUR/USD", interval="1h/4h/1day")` → `list[OHLCVBar]`
- Real-time price: `price(symbol="EUR/USD")` → SSE `price.updated` event
- Cross-asset data: Keep on yfinance (DXY, VIX, STOXX600 not reliably available on Twelve Data free tier)

## R4: APScheduler + FastAPI Integration

**Decision**: Use existing APScheduler 3.11.x `AsyncIOScheduler` with FastAPI `lifespan` context manager.

**Rationale**: APScheduler is already a dependency. The `lifespan` pattern starts the scheduler on app startup and cleanly shuts it down on exit. Single process means no job duplication issues.

**Integration pattern**:
- FastAPI lifespan starts: initialize orchestrator → start scheduler → start Twelve Data poller
- FastAPI lifespan stops: shutdown scheduler → stop Twelve Data poller → cleanup
- Scheduler publishes events to EventBus (same in-process bus that SSE clients consume from)

**Alternatives considered**:
- **APScheduler 4.x**: Still alpha (4.0.0a6). Not production-ready.
- **Celery**: Requires Redis/RabbitMQ broker. Overkill for single-process.
- **FastAPI BackgroundTasks**: Only for fire-and-forget per-request tasks. Not suitable for periodic scheduling.

## R5: CORS Configuration

**Decision**: Use FastAPI built-in `CORSMiddleware` with configurable origins from environment variable.

**Rationale**: Standard approach. Origins loaded from `CORS_ORIGINS` env var (comma-separated). Default to `["http://localhost:3000"]` for local development.

**Key settings**:
- `allow_origins`: From env var (list of frontend origins)
- `allow_methods`: `["GET", "POST", "PUT", "DELETE"]`
- `allow_credentials`: `True`
- `allow_headers`: `["*"]`
- SSE endpoints: CORS headers set on initial GET; streaming response inherits them

## R6: API Architecture Pattern

**Decision**: Router-per-domain with dependency injection. Pydantic v2 response models.

**Rationale**: Mirrors the existing CLI structure (one command module per domain). Dependency injection via FastAPI `Depends()` for DB session, settings, and orchestrator singleton.

**Key patterns**:
- **App factory**: `create_app(settings)` returns configured FastAPI instance
- **Singleton orchestrator**: Created in lifespan, injected via `Depends(get_orchestrator)`
- **DB session per request**: `Depends(get_db_session)` yields SQLAlchemy session
- **Decimal → string serialization**: All `Decimal` fields serialized as strings in JSON to preserve precision
- **Pagination**: Offset/limit with total count in response metadata
- **Error responses**: Consistent `{"error": {"code": str, "message": str}}` shape

## R7: Existing Codebase Assessment

**Finding**: No existing API infrastructure. The platform is purely CLI-based.

**What exists and can be reused directly**:
- 17 ORM models in `src/data/models.py` — query directly via SQLAlchemy
- 25 repository functions in `src/data/repository.py` — all the DB queries API needs
- `PipelineOrchestrator` — `run_cycle()`, `get_status()`, `persist_signals()`, `check_and_inject_events()`
- `DataPipeline.build_snapshot()` — returns full `DataSnapshot` with all market context
- `BacktestEngine.run_wfa()` — already wired in CLI
- Settings classes with Pydantic v2 — extend for API-specific settings
- Docker setup with port 8000 exposed but unused

**What needs to be created**:
- `src/api/` module (~12 files: app, deps, events, 9 routers, schemas)
- `src/clients/twelve_data.py` (~100 lines: wrapper with rate limiting)
- New settings classes: `ApiSettings`, `TwelveDataSettings`
- Dockerfile CMD update: `uvicorn` instead of `apex run`
- docker-compose: add `TWELVE_DATA_API_KEY` env var, expose port mapping

**Migration path**: The CLI (`apex run`, `apex status`, etc.) continues to work alongside the API. Both share the same orchestrator and database. The API is an additional interface, not a replacement.
