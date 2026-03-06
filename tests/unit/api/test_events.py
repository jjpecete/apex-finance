"""Unit tests for EventBus and SSEConnectionManager (RED — T008)."""

from __future__ import annotations

import pytest

from src.api.events import Event, EventBus


@pytest.fixture
def event_bus() -> EventBus:
    return EventBus()


@pytest.mark.asyncio
async def test_publish_subscribe(event_bus: EventBus) -> None:
    """A subscriber receives published events."""
    queue = event_bus.subscribe()
    event = Event(event_type="signal.new", payload={"id": "123"})
    await event_bus.publish(event)
    received = queue.get_nowait()
    assert received.event_type == "signal.new"
    assert received.payload["id"] == "123"
    event_bus.unsubscribe(queue)


@pytest.mark.asyncio
async def test_broadcast_to_multiple_queues(event_bus: EventBus) -> None:
    """Events fan out to all subscribers."""
    q1 = event_bus.subscribe()
    q2 = event_bus.subscribe()
    event = Event(event_type="cycle.completed", payload={})
    await event_bus.publish(event)
    assert q1.get_nowait().event_type == "cycle.completed"
    assert q2.get_nowait().event_type == "cycle.completed"
    event_bus.unsubscribe(q1)
    event_bus.unsubscribe(q2)


@pytest.mark.asyncio
async def test_full_queue_drops_event(event_bus: EventBus) -> None:
    """When a subscriber's queue is full, new events are dropped without error."""
    queue = event_bus.subscribe()
    # Fill the queue
    for i in range(100):
        await event_bus.publish(Event(event_type="test", payload={"i": i}))
    # Queue should be full (maxsize=100), next publish should not raise
    await event_bus.publish(Event(event_type="test", payload={"i": 100}))
    assert queue.qsize() == 100
    event_bus.unsubscribe(queue)


@pytest.mark.asyncio
async def test_event_buffer_stores_last_1000(event_bus: EventBus) -> None:
    """EventBus keeps the last 1000 events for replay."""
    for i in range(1050):
        await event_bus.publish(Event(event_type="test", payload={"i": i}))
    buffer = event_bus.get_buffer()
    assert len(buffer) == 1000
    # Oldest should be i=50 (0-49 evicted)
    assert buffer[0].payload["i"] == 50


@pytest.mark.asyncio
async def test_replay_from_event_id(event_bus: EventBus) -> None:
    """Replay returns events after a given event_id."""
    events = []
    for i in range(5):
        e = Event(event_type="test", payload={"i": i})
        await event_bus.publish(e)
        events.append(e)

    # Replay from the 3rd event (index 2) — should get events 3 and 4
    replayed = event_bus.replay_from(events[2].event_id)
    assert len(replayed) == 2
    assert replayed[0].payload["i"] == 3
    assert replayed[1].payload["i"] == 4


@pytest.mark.asyncio
async def test_replay_unknown_id_returns_empty(event_bus: EventBus) -> None:
    """Replay with unknown event_id returns empty list (no anchor point)."""
    for i in range(3):
        await event_bus.publish(Event(event_type="test", payload={"i": i}))
    replayed = event_bus.replay_from("nonexistent-id")
    assert len(replayed) == 0
