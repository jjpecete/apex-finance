"""SSE stream endpoint for real-time updates."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from src.api.deps import get_event_bus
from src.api.events import EventBus

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api", tags=["stream"])


async def _event_generator(
    request: Request,
    event_bus: EventBus,
    last_event_id: str | None = None,
) -> AsyncGenerator[str, None]:
    """Generate SSE events from the event bus."""
    queue = event_bus.subscribe()
    try:
        # Replay missed events if last_event_id provided
        if last_event_id:
            for event in event_bus.replay_from(last_event_id):
                yield f"event: {event.event_type}\nid: {event.event_id}\ndata: {json.dumps(event.payload)}\n\n"

        while True:
            if await request.is_disconnected():
                break
            try:
                event = await asyncio.wait_for(queue.get(), timeout=15.0)
                yield f"event: {event.event_type}\nid: {event.event_id}\ndata: {json.dumps(event.payload)}\n\n"
            except TimeoutError:
                # Send keep-alive ping
                yield ":ping\n\n"
    finally:
        event_bus.unsubscribe(queue)
        logger.debug("sse_client_disconnected")


@router.get("/stream")
async def stream_events(
    request: Request,
    last_event_id: str | None = None,
    event_bus: EventBus = Depends(get_event_bus),
) -> StreamingResponse:
    """SSE endpoint for real-time event streaming."""
    return StreamingResponse(
        _event_generator(request, event_bus, last_event_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
