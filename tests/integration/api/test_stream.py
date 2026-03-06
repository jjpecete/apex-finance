"""Integration test for SSE stream (T029).

Tests the EventBus replay mechanism and SSE endpoint availability.
Full streaming tests require a real async server (not TestClient).
"""

from __future__ import annotations

import asyncio

from src.api.events import Event, EventBus


def test_sse_replay_from_buffer(event_bus: EventBus) -> None:
    """EventBus replay_from returns events after given ID."""
    loop = asyncio.new_event_loop()
    events = []
    for i in range(3):
        evt = Event(event_type="test", payload={"n": i})
        loop.run_until_complete(event_bus.publish(evt))
        events.append(evt)
    loop.close()

    replayed = event_bus.replay_from(events[0].event_id)
    assert len(replayed) == 2
    assert replayed[0].payload["n"] == 1
    assert replayed[1].payload["n"] == 2


def test_sse_replay_unknown_id(event_bus: EventBus) -> None:
    """Replay with unknown ID returns empty list."""
    replayed = event_bus.replay_from("nonexistent-id")
    assert len(replayed) == 0


def test_sse_buffer_limit(event_bus: EventBus) -> None:
    """EventBus buffer stores max 1000 events."""
    loop = asyncio.new_event_loop()
    for i in range(1050):
        loop.run_until_complete(
            event_bus.publish(Event(event_type="test", payload={"n": i}))
        )
    loop.close()

    buf = event_bus.get_buffer()
    assert len(buf) == 1000
    assert buf[0].payload["n"] == 50  # First 50 were evicted
