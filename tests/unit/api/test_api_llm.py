"""Unit tests for LLM status endpoint (T019)."""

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
    # Default: no LLM status
    type(orch).last_llm_status = PropertyMock(return_value=None)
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


def test_llm_status_with_data(client: TestClient, mock_orchestrator) -> None:
    """GET /api/llm/status returns 200 with LLM data when available."""
    type(mock_orchestrator).last_llm_status = PropertyMock(return_value={
        "cb_classification": {
            "label": "hawkish",
            "score": 0.85,
            "confidence": 0.92,
            "sentences": [
                {
                    "sentence": "The committee decided to raise rates.",
                    "label": "hawkish",
                    "confidence": 0.95,
                },
            ],
        },
        "sentiment_details": [
            {"headline": "Fed signals rate pause", "score": -0.3, "label": "negative"},
            {"headline": "EUR rallies on data", "score": 0.6, "label": "positive"},
        ],
        "sentiment_aggregate": 0.15,
        "self_consistency": {
            "label": "hawkish",
            "score": 0.85,
            "confidence": 0.90,
            "agreement": 0.80,
            "n_runs": 5,
            "passed": True,
        },
        "confidence_modulation": {
            "base_confidence": 0.72,
            "adjustment": 0.03,
            "final_confidence": 0.75,
            "cb_contribution": 0.01,
            "sentiment_contribution": 0.015,
            "consistency_contribution": 0.005,
            "skipped": False,
            "skip_reason": None,
        },
        "models_loaded": ["FOMC-RoBERTa", "FinBERT"],
        "timestamp": "2026-03-05T10:00:00+00:00",
    })

    response = client.get("/api/llm/status")
    assert response.status_code == 200
    data = response.json()

    # CB classification
    assert data["cb_classification"] is not None
    assert data["cb_classification"]["label"] == "hawkish"
    assert data["cb_classification"]["score"] == 0.85
    assert data["cb_classification"]["confidence"] == 0.92
    assert len(data["cb_classification"]["sentences"]) == 1
    assert data["cb_classification"]["sentences"][0]["label"] == "hawkish"

    # Sentiment
    assert len(data["sentiment_details"]) == 2
    assert data["sentiment_details"][0]["headline"] == "Fed signals rate pause"
    assert data["sentiment_details"][0]["score"] == -0.3
    assert data["sentiment_aggregate"] == 0.15

    # Self-consistency
    assert data["self_consistency"] is not None
    assert data["self_consistency"]["passed"] is True
    assert data["self_consistency"]["n_runs"] == 5
    assert data["self_consistency"]["agreement"] == 0.80

    # Confidence modulation
    assert data["confidence_modulation"] is not None
    assert data["confidence_modulation"]["base_confidence"] == 0.72
    assert data["confidence_modulation"]["final_confidence"] == 0.75
    assert data["confidence_modulation"]["skipped"] is False
    assert data["confidence_modulation"]["skip_reason"] is None

    # Models and timestamp
    assert data["models_loaded"] == ["FOMC-RoBERTa", "FinBERT"]
    assert data["timestamp"] == "2026-03-05T10:00:00+00:00"


def test_llm_status_no_data(client: TestClient, mock_orchestrator) -> None:
    """GET /api/llm/status returns 200 with null fields when no LLM data."""
    type(mock_orchestrator).last_llm_status = PropertyMock(return_value=None)

    response = client.get("/api/llm/status")
    assert response.status_code == 200
    data = response.json()

    assert data["cb_classification"] is None
    assert data["sentiment_details"] == []
    assert data["sentiment_aggregate"] is None
    assert data["self_consistency"] is None
    assert data["confidence_modulation"] is None
    assert data["models_loaded"] == []
    assert data["timestamp"] is None
