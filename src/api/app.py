"""FastAPI application factory with lifespan management."""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.api.deps import set_event_bus, set_orchestrator, set_settings
from src.api.events import EventBus
from src.api.schemas.common import ErrorDetail, ErrorResponse
from src.config.settings import Settings

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Initialize and teardown application resources."""
    settings = Settings.from_yaml()
    set_settings(settings)

    # EventBus
    event_bus = EventBus()
    set_event_bus(event_bus)
    app.state.event_bus = event_bus

    # Database
    db_available = False
    if settings.database.url:
        try:
            from src.data.repository import init_db

            init_db(settings.database.url)
            db_available = True
            logger.info("database_initialized", url=settings.database.url.split("@")[-1])
        except Exception:
            logger.warning("database_init_failed")

    # Orchestrator
    from src.pipeline.orchestrator import PipelineOrchestrator

    demo = not db_available
    orchestrator = PipelineOrchestrator(settings, demo=demo)
    set_orchestrator(orchestrator)
    app.state.orchestrator = orchestrator

    app.state.start_time = time.monotonic()

    logger.info("api_startup_complete", demo=demo)

    yield

    logger.info("api_shutdown")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="APEX Platform API",
        description="APEX Multi-Agent EUR/USD Trading Platform API",
        version="0.4.0",
        lifespan=_lifespan,
    )

    # --- CORS ---
    if settings is None:
        cors_origins = ["http://localhost:3000"]
    else:
        cors_origins = [o.strip() for o in settings.api.cors_origins.split(",")]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["*"],
    )

    # --- Request logging middleware ---
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = str(uuid.uuid4())[:8]
        start = time.monotonic()
        response = await call_next(request)
        duration_ms = round((time.monotonic() - start) * 1000, 1)
        logger.info(
            "http_request",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration_ms,
        )
        return response

    # --- Exception handlers ---
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        error = ErrorResponse(
            error=ErrorDetail(
                code=_status_to_code(exc.status_code),
                message=str(exc.detail),
            )
        )
        return JSONResponse(status_code=exc.status_code, content=error.model_dump())

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        error = ErrorResponse(
            error=ErrorDetail(
                code="VALIDATION_ERROR",
                message=str(exc.errors()),
            )
        )
        return JSONResponse(status_code=422, content=error.model_dump())

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error", path=request.url.path)
        error = ErrorResponse(
            error=ErrorDetail(
                code="INTERNAL_ERROR",
                message="An unexpected error occurred",
            )
        )
        return JSONResponse(status_code=500, content=error.model_dump())

    # --- Routers ---
    from src.api.routers.backtest import router as backtest_router
    from src.api.routers.config import router as config_router
    from src.api.routers.cross_asset import router as cross_asset_router
    from src.api.routers.health import router as health_router
    from src.api.routers.llm import router as llm_router
    from src.api.routers.macro import router as macro_router
    from src.api.routers.market import router as market_router
    from src.api.routers.pipeline import router as pipeline_router
    from src.api.routers.portfolio import router as portfolio_router
    from src.api.routers.signals import router as signals_router
    from src.api.routers.stream import router as stream_router
    from src.api.routers.trades import router as trades_router

    app.include_router(health_router)
    app.include_router(portfolio_router)
    app.include_router(signals_router)
    app.include_router(pipeline_router)
    app.include_router(stream_router)
    app.include_router(market_router)
    app.include_router(macro_router)
    app.include_router(cross_asset_router)
    app.include_router(trades_router)
    app.include_router(backtest_router)
    app.include_router(config_router)
    app.include_router(llm_router)

    return app


def _status_to_code(status_code: int) -> str:
    """Map HTTP status codes to error code strings."""
    mapping = {
        400: "BAD_REQUEST",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
        500: "INTERNAL_ERROR",
        503: "SERVICE_UNAVAILABLE",
    }
    return mapping.get(status_code, f"HTTP_{status_code}")
