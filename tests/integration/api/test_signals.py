"""Integration test for signal CRUD (T020)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


def _make_signal(**overrides):
    defaults = {
        "id": 1,
        "created_at": datetime(2026, 3, 1, 12, 0, tzinfo=UTC),
        "pair": "EUR_USD",
        "direction": "LONG",
        "strength": Decimal("0.7500"),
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


def test_list_signals(client: TestClient) -> None:
    """List returns paginated signals."""
    sigs = [_make_signal(id=i) for i in range(3)]
    with patch("src.api.routers.signals.get_recent_signals", return_value=sigs):
        response = client.get("/api/signals")
    assert response.status_code == 200
    assert len(response.json()["data"]) == 3


def test_list_signals_filter_by_status(client: TestClient) -> None:
    """List with status filter calls get_signals_by_status."""
    sigs = [_make_signal(status="approved")]
    with patch("src.api.routers.signals.get_signals_by_status", return_value=sigs) as mock_fn:
        response = client.get("/api/signals?status=approved")
    assert response.status_code == 200
    mock_fn.assert_called_once()


def test_signal_detail(client: TestClient) -> None:
    """Detail returns component scores and reasoning."""
    sig = _make_signal()
    reasoning = MagicMock()
    reasoning.agent_name = "tech"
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
    assert data["component_scores"]["technical"] == "0.80"
    assert len(data["reasoning"]) == 1


def test_signal_not_found(client: TestClient) -> None:
    """404 for missing signal."""
    with patch("src.api.routers.signals.get_signal", return_value=None):
        response = client.get("/api/signals/999")
    assert response.status_code == 404


def test_approve_signal(client: TestClient) -> None:
    """Approve transitions generated -> approved."""
    sig = _make_signal(status="generated")
    updated = MagicMock()
    updated.status = "approved"
    with (
        patch("src.api.routers.signals.get_signal", return_value=sig),
        patch("src.api.routers.signals.update_signal_status", return_value=updated),
    ):
        response = client.post("/api/signals/1/approve")
    assert response.status_code == 200
    assert response.json()["status"] == "approved"


def test_reject_signal(client: TestClient) -> None:
    """Reject transitions generated -> rejected."""
    sig = _make_signal(status="generated")
    updated = MagicMock()
    updated.status = "rejected"
    with (
        patch("src.api.routers.signals.get_signal", return_value=sig),
        patch("src.api.routers.signals.update_signal_status", return_value=updated),
    ):
        response = client.post("/api/signals/1/reject", json={"reason": "Low confidence"})
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"


def test_invalid_transition_409(client: TestClient) -> None:
    """409 on invalid state transition (approved -> approved)."""
    sig = _make_signal(status="approved")
    with patch("src.api.routers.signals.get_signal", return_value=sig):
        response = client.post("/api/signals/1/approve")
    assert response.status_code == 409
