"""Unit tests for pipeline last-cycle endpoint (T020)."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from unittest.mock import MagicMock, PropertyMock

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.deps import (
    get_db_session,
    get_event_bus,
    get_orchestrator,
    get_settings,
    set_event_bus,
    set_orchestrator,
    set_settings,
)
from src.api.events import EventBus


@pytest.fixture
def mock_settings():
    settings = MagicMock()
    settings.database.url = ""
    settings.api.host = "0.0.0.0"
    settings.api.port = 8000
    settings.api.cors_origins = "http://localhost:3000"
    settings.trust_weights.technical = 0.25
    settings.trust_weights.macro = 0.35
    settings.trust_weights.cross_asset = 0.20
    settings.trust_weights.sentiment = 0.20
    settings.trust_weights.adjustment_step = 0.05
    settings.strategy_a.model_dump.return_value = {"ema_fast": 50, "ema_slow": 200}
    settings.strategy_b.model_dump.return_value = {"bb_period": 20, "bb_std": 2.0}
    settings.strategy_c.model_dump.return_value = {"surprise_threshold": 2.0}
    return settings


@pytest.fixture
def mock_orchestrator():
    orch = MagicMock()
    orch.get_status.return_value = {
        "balance": 100000.0,
        "nav": 100500.0,
        "unrealized_pl": 500.0,
        "drawdown_pct": 0.5,
        "max_drawdown_pct": 2.3,
        "open_trade_count": 2,
        "cppi_multiplier": 3.0,
        "aggregate_risk_pct": 1.5,
    }
    orch._reflection = None
    orch._generator = MagicMock()
    orch._generator._trust_weights = {
        "technical": 0.25,
        "macro": 0.35,
        "cross_asset": 0.20,
        "sentiment": 0.20,
    }
    orch.run_cycle.return_value = []
    orch.check_and_inject_events.return_value = None
    orch.persist_signals.return_value = None
    # Default: no cycle report
    type(orch).last_cycle_report = PropertyMock(return_value=None)
    return orch


@pytest.fixture
def event_bus():
    return EventBus()


@pytest.fixture
def mock_db_session():
    return MagicMock()


@pytest.fixture
def client(mock_settings, mock_orchestrator, event_bus, mock_db_session):
    set_settings(mock_settings)
    set_orchestrator(mock_orchestrator)
    set_event_bus(event_bus)

    @asynccontextmanager
    async def fake_lifespan(app):
        app.state.event_bus = event_bus
        app.state.orchestrator = mock_orchestrator
        app.state.start_time = time.monotonic()
        yield

    app = create_app(settings=mock_settings)
    app.router.lifespan_context = fake_lifespan

    app.dependency_overrides[get_settings] = lambda: mock_settings
    app.dependency_overrides[get_orchestrator] = lambda: mock_orchestrator
    app.dependency_overrides[get_event_bus] = lambda: event_bus

    async def override_db():
        yield mock_db_session

    app.dependency_overrides[get_db_session] = override_db

    return TestClient(app)


def test_last_cycle_with_data(client: TestClient, mock_orchestrator) -> None:
    """GET /api/pipeline/last-cycle returns 200 with stage data."""
    type(mock_orchestrator).last_cycle_report = PropertyMock(return_value={
        "timestamp": "2026-03-05T10:00:00+00:00",
        "duration_seconds": 3.45,
        "signals_generated": 2,
        "stages": [
            {
                "name": "portfolio_sync",
                "status": "completed",
                "duration_ms": 120.5,
                "outputs": {},
                "filter_reason": None,
            },
            {
                "name": "data_snapshot",
                "status": "completed",
                "duration_ms": 1500.3,
                "outputs": {"pair": "EUR_USD"},
                "filter_reason": None,
            },
            {
                "name": "persist_snapshot",
                "status": "completed",
                "duration_ms": 450.0,
                "outputs": {},
                "filter_reason": None,
            },
            {
                "name": "signal_generation",
                "status": "completed",
                "duration_ms": 1200.8,
                "outputs": {"signals_count": 2},
                "filter_reason": None,
            },
        ],
    })

    response = client.get("/api/pipeline/last-cycle")
    assert response.status_code == 200
    data = response.json()

    assert data["timestamp"] == "2026-03-05T10:00:00+00:00"
    assert data["duration_seconds"] == 3.45
    assert data["signals_generated"] == 2
    assert len(data["stages"]) == 4

    # Verify stage details
    assert data["stages"][0]["name"] == "portfolio_sync"
    assert data["stages"][0]["status"] == "completed"
    assert data["stages"][0]["duration_ms"] == 120.5
    assert data["stages"][0]["filter_reason"] is None

    assert data["stages"][1]["name"] == "data_snapshot"
    assert data["stages"][1]["outputs"]["pair"] == "EUR_USD"

    assert data["stages"][3]["name"] == "signal_generation"
    assert data["stages"][3]["outputs"]["signals_count"] == 2


def test_last_cycle_no_data(client: TestClient, mock_orchestrator) -> None:
    """GET /api/pipeline/last-cycle returns 200 with empty stages when no cycle run."""
    type(mock_orchestrator).last_cycle_report = PropertyMock(return_value=None)

    response = client.get("/api/pipeline/last-cycle")
    assert response.status_code == 200
    data = response.json()

    assert data["timestamp"] is None
    assert data["duration_seconds"] is None
    assert data["signals_generated"] == 0
    assert data["stages"] == []
