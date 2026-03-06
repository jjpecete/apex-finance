"""Contract test for signal endpoints (T019)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import patch

from fastapi.testclient import TestClient


def _make_signal(**overrides):
    from unittest.mock import MagicMock
    defaults = {
        "id": 1,
        "created_at": datetime(2026, 3, 1, 12, 0, tzinfo=UTC),
        "pair": "EUR_USD",
        "direction": "LONG",
        "strength": Decimal("0.75"),
        "regime": "trending",
        "entry_price": Decimal("1.08500"),
        "stop_loss": Decimal("1.08000"),
        "take_profit": Decimal("1.09500"),
        "position_size": Decimal("10000"),
        "technical_score": Decimal("0.80"),
        "macro_score": Decimal("0.65"),
        "cross_asset_score": Decimal("0.70"),
        "sentiment_score": Decimal("0.55"),
        "llm_conviction": Decimal("0.72"),
        "final_confidence": Decimal("0.71"),
        "status": "generated",
        "user_action": None,
        "user_notes": None,
        "strategy_id": None,
    }
    defaults.update(overrides)
    obj = MagicMock()
    for k, v in defaults.items():
        setattr(obj, k, v)
    return obj


def test_signal_list_shape(client: TestClient) -> None:
    """List response has data[] and pagination."""
    sig = _make_signal()
    with patch("src.api.routers.signals.get_recent_signals", return_value=[sig]):
        response = client.get("/api/signals")
    assert response.status_code == 200
    data = response.json()
    assert "data" in data
    assert "pagination" in data
    assert isinstance(data["data"], list)
    assert len(data["data"]) == 1

    item = data["data"][0]
    for field in ("id", "pair", "direction", "regime", "status", "created_at"):
        assert field in item, f"Missing field: {field}"


def test_signal_detail_shape(client: TestClient) -> None:
    """Detail response has component_scores and reasoning[]."""
    sig = _make_signal()
    from unittest.mock import MagicMock
    reasoning = MagicMock()
    reasoning.agent_name = "technical_agent"
    reasoning.role = "analyzer"
    reasoning.input_summary = "data"
    reasoning.output = "bullish"
    reasoning.model_used = None
    reasoning.tokens_used = None
    reasoning.cost_usd = None

    with (
        patch("src.api.routers.signals.get_signal", return_value=sig),
        patch("src.api.routers.signals.get_reasoning_for_signal", return_value=[reasoning]),
    ):
        response = client.get("/api/signals/1")
    assert response.status_code == 200
    data = response.json()
    assert "component_scores" in data
    assert "reasoning" in data
    assert isinstance(data["reasoning"], list)

    cs = data["component_scores"]
    for field in ("technical", "macro", "cross_asset", "sentiment"):
        assert field in cs


def test_signal_action_shape(client: TestClient) -> None:
    """Action response has id, status, updated_at."""
    sig = _make_signal()
    from unittest.mock import MagicMock
    updated = MagicMock()
    updated.status = "approved"

    with (
        patch("src.api.routers.signals.get_signal", return_value=sig),
        patch("src.api.routers.signals.update_signal_status", return_value=updated),
    ):
        response = client.post("/api/signals/1/approve")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert data["status"] == "approved"
    assert "updated_at" in data
