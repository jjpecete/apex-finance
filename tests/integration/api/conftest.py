"""Shared fixtures for API integration tests."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from unittest.mock import MagicMock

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
    orch.signal_to_dict.return_value = {
        "id": "1",
        "direction": "LONG",
        "confidence": "0.75",
        "status": "generated",
    }
    return orch


@pytest.fixture
def event_bus():
    return EventBus()


@pytest.fixture
def mock_db_session():
    return MagicMock()


@pytest.fixture
def client(mock_settings, mock_orchestrator, event_bus, mock_db_session):
    # Set globals BEFORE creating app/client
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

    # Override all deps
    app.dependency_overrides[get_settings] = lambda: mock_settings
    app.dependency_overrides[get_orchestrator] = lambda: mock_orchestrator
    app.dependency_overrides[get_event_bus] = lambda: event_bus

    async def override_db():
        yield mock_db_session

    app.dependency_overrides[get_db_session] = override_db

    return TestClient(app)
