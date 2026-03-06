"""Integration tests for the health endpoint (T013)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app


@pytest.fixture
def client() -> TestClient:
    app = create_app()
    return TestClient(app)


def test_health_200(client: TestClient) -> None:
    """Health endpoint returns 200 with expected fields."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ("healthy", "degraded")
    assert "version" in data
    assert "database" in data
    assert "scheduler" in data
    assert "uptime_seconds" in data
    assert isinstance(data["uptime_seconds"], float)


def test_health_db_unavailable(client: TestClient) -> None:
    """Health returns degraded status when DB is unavailable."""
    mock_engine = MagicMock()
    mock_engine.connect.side_effect = Exception("DB down")
    with patch("src.data.repository._engine", mock_engine):
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["database"] == "unavailable"
        assert data["status"] == "degraded"
