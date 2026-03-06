"""Contract test for trade endpoints (T050)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


def _make_trade(**overrides):
    defaults = {
        "id": 1,
        "signal_id": 1,
        "pair": "EUR_USD",
        "direction": "LONG",
        "entry_price": Decimal("1.08500"),
        "exit_price": None,
        "stop_loss": Decimal("1.08000"),
        "take_profit": Decimal("1.09500"),
        "position_size": Decimal("10000"),
        "pnl_pips": None,
        "pnl_usd": None,
        "status": "open",
        "entry_time": datetime(2026, 3, 1, 12, 0, tzinfo=UTC),
        "exit_time": None,
        "exit_reason": None,
    }
    defaults.update(overrides)
    obj = MagicMock()
    for k, v in defaults.items():
        setattr(obj, k, v)
    return obj


def test_trade_list_shape(client: TestClient) -> None:
    """List response has data[] with pagination."""
    trade = _make_trade()
    with patch("src.api.routers.trades.get_trades", return_value=[trade]):
        response = client.get("/api/trades")
    assert response.status_code == 200
    data = response.json()
    assert "data" in data
    assert "pagination" in data
    item = data["data"][0]
    for field in ("id", "signal_id", "pair", "direction", "entry_price", "status", "entry_time"):
        assert field in item, f"Missing: {field}"


def test_trade_detail_with_reflection(client: TestClient) -> None:
    """Detail response includes reflection for closed trades."""
    trade = _make_trade(
        status="closed",
        exit_price=Decimal("1.09200"),
        pnl_pips=Decimal("70"),
        pnl_usd=Decimal("700"),
        exit_time=datetime(2026, 3, 2, 12, 0, tzinfo=UTC),
        exit_reason="take_profit",
    )
    reflection = MagicMock()
    reflection.reflection_text = "Good trade."
    reflection.most_predictive = "technical"
    reflection.least_predictive = "sentiment"
    reflection.weights_before = {"technical": 0.25}
    reflection.weights_after = {"technical": 0.30}
    reflection.lesson_summary = "Trend following works."

    with (
        patch("src.api.routers.trades.get_trade", return_value=trade),
        patch("src.api.routers.trades.get_reflection_for_trade", return_value=reflection),
    ):
        response = client.get("/api/trades/1")
    assert response.status_code == 200
    data = response.json()
    assert data["reflection"] is not None
    assert "reflection_text" in data["reflection"]
    assert "lesson_summary" in data["reflection"]
