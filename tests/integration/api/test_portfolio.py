"""Integration test for portfolio endpoint (T015)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_portfolio_status_values(client: TestClient) -> None:
    """Portfolio returns values from orchestrator.get_status()."""
    response = client.get("/api/portfolio/status")
    assert response.status_code == 200
    data = response.json()
    assert data["balance"] == "100000.0"
    assert data["nav"] == "100500.0"
    assert data["unrealized_pl"] == "500.0"
    assert data["open_trade_count"] == 2
    assert data["cppi_multiplier"] == "3.0"


def test_portfolio_demo_mode(client: TestClient, mock_orchestrator) -> None:
    """Demo mode returns default balance."""
    mock_orchestrator.get_status.return_value = {
        "balance": 50000.0,
        "nav": 50000.0,
        "unrealized_pl": 0.0,
        "drawdown_pct": 0.0,
        "max_drawdown_pct": 0.0,
        "open_trade_count": 0,
        "cppi_multiplier": 3.0,
        "aggregate_risk_pct": 0.0,
    }
    response = client.get("/api/portfolio/status")
    assert response.status_code == 200
    data = response.json()
    assert data["balance"] == "50000.0"
    assert data["open_trade_count"] == 0
