"""In-process event bus with SSE connection management."""

from __future__ import annotations

import asyncio
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class Event:
    """A single event for the bus."""

    event_type: str
    payload: dict[str, Any]
    event_id: str = field(default_factory=lambda: f"evt_{uuid.uuid4()}")
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


class EventBus:
    """Broadcast fan-out event bus using asyncio.Queue per subscriber."""

    def __init__(self, buffer_size: int = 1000) -> None:
        self._subscribers: list[asyncio.Queue[Event]] = []
        self._buffer: deque[Event] = deque(maxlen=buffer_size)

    def subscribe(self) -> asyncio.Queue[Event]:
        """Create a new subscriber queue."""
        queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=100)
        self._subscribers.append(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[Event]) -> None:
        """Remove a subscriber queue."""
        import contextlib

        with contextlib.suppress(ValueError):
            self._subscribers.remove(queue)

    async def publish(self, event: Event) -> None:
        """Publish an event to all subscribers and the replay buffer."""
        self._buffer.append(event)
        for queue in self._subscribers:
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                logger.debug("event_dropped_queue_full", event_type=event.event_type)

    def get_buffer(self) -> list[Event]:
        """Return the current event buffer as a list."""
        return list(self._buffer)

    def replay_from(self, event_id: str) -> list[Event]:
        """Return all events after the given event_id."""
        buffer = list(self._buffer)
        for i, event in enumerate(buffer):
            if event.event_id == event_id:
                return buffer[i + 1 :]
        # Unknown ID — return empty (no known anchor point)
        return []

    @property
    def subscriber_count(self) -> int:
        """Number of active subscribers."""
        return len(self._subscribers)
