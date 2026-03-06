"""Health check endpoint."""

from __future__ import annotations

import time

import structlog
from fastapi import APIRouter, Request

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(request: Request) -> dict:
    """Return API health status."""
    uptime = 0.0
    if hasattr(request.app.state, "start_time"):
        uptime = round(time.monotonic() - request.app.state.start_time, 1)

    db_status = "unknown"
    try:
        from src.data.repository import _engine

        if _engine is not None:
            from sqlalchemy import text

            with _engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            db_status = "connected"
        else:
            db_status = "not_configured"
    except Exception:
        db_status = "unavailable"

    status = "healthy" if db_status != "unavailable" else "degraded"

    return {
        "status": status,
        "version": "0.4.0",
        "database": db_status,
        "scheduler": "running",
        "uptime_seconds": uptime,
    }
