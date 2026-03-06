"""Integration test for pipeline trigger (T025)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_trigger_cycle_demo(client: TestClient) -> None:
    """Trigger returns completed status with signals."""
    response = client.post("/api/pipeline/trigger")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert isinstance(data["signals_generated"], int)
    assert isinstance(data["duration_seconds"], float)
    assert data["portfolio"]["balance"] == "100000.0"


def test_trigger_concurrent_rejection(client: TestClient) -> None:
    """Second concurrent trigger returns 409."""
    import asyncio

    from src.api.routers.pipeline import _cycle_lock

    async def lock_it():
        await _cycle_lock.acquire()

    loop = asyncio.new_event_loop()
    loop.run_until_complete(lock_it())

    try:
        response = client.post("/api/pipeline/trigger")
        assert response.status_code == 409
        assert "already running" in response.json()["error"]["message"]
    finally:
        _cycle_lock.release()
        loop.close()
