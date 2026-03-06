"""Integration test for trade management (T051)."""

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


def test_list_trades(client: TestClient) -> None:
    """List trades returns paginated results."""
    trades = [_make_trade(id=i) for i in range(3)]
    with patch("src.api.routers.trades.get_trades", return_value=trades):
        response = client.get("/api/trades")
    assert response.status_code == 200
    data = response.json()
    assert len(data["data"]) == 3


def test_list_trades_filter_status(client: TestClient) -> None:
    """List trades with status filter."""
    trades = [_make_trade(status="open")]
    with patch("src.api.routers.trades.get_trades", return_value=trades):
        response = client.get("/api/trades?status=open")
    assert response.status_code == 200
    assert len(response.json()["data"]) == 1


def test_trade_detail(client: TestClient) -> None:
    """Trade detail returns trade info without reflection for open trade."""
    trade = _make_trade()
    with patch("src.api.routers.trades.get_trade", return_value=trade):
        response = client.get("/api/trades/1")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "open"
    assert data["reflection"] is None


def test_trade_detail_with_reflection(client: TestClient) -> None:
    """Closed trade detail includes reflection."""
    trade = _make_trade(
        status="closed",
        exit_price=Decimal("1.09200"),
        pnl_pips=Decimal("70"),
        exit_time=datetime(2026, 3, 2, 12, 0, tzinfo=UTC),
    )
    ref = MagicMock()
    ref.reflection_text = "Good trade."
    ref.most_predictive = "technical"
    ref.least_predictive = "sentiment"
    ref.weights_before = {"technical": 0.25}
    ref.weights_after = {"technical": 0.30}
    ref.lesson_summary = "Trend works."

    with (
        patch("src.api.routers.trades.get_trade", return_value=trade),
        patch("src.api.routers.trades.get_reflection_for_trade", return_value=ref),
    ):
        response = client.get("/api/trades/1")
    assert response.status_code == 200
    data = response.json()
    assert data["reflection"]["most_predictive"] == "technical"


def test_trade_not_found(client: TestClient) -> None:
    """404 for missing trade."""
    with patch("src.api.routers.trades.get_trade", return_value=None):
        response = client.get("/api/trades/999")
    assert response.status_code == 404
