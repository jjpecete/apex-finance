"""Contract test for POST /api/pipeline/trigger (T024)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_pipeline_trigger_200_shape(client: TestClient) -> None:
    """Trigger response has status, signals_generated, signals[], regime, portfolio, duration_seconds."""
    response = client.post("/api/pipeline/trigger")
    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "completed"
    assert isinstance(data["signals_generated"], int)
    assert isinstance(data["signals"], list)
    assert "regime" in data
    assert "portfolio" in data
    assert isinstance(data["duration_seconds"], float)

    if data["portfolio"]:
        assert "balance" in data["portfolio"]
        assert "nav" in data["portfolio"]


def test_pipeline_trigger_409_shape(client: TestClient) -> None:
    """Concurrent trigger returns 409 with error code."""
    import asyncio

    from src.api.routers.pipeline import _cycle_lock

    # Simulate locked state
    async def lock_it():
        await _cycle_lock.acquire()

    loop = asyncio.new_event_loop()
    loop.run_until_complete(lock_it())

    try:
        response = client.post("/api/pipeline/trigger")
        assert response.status_code == 409
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] == "CONFLICT"
    finally:
        _cycle_lock.release()
        loop.close()
