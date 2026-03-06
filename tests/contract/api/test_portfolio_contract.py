"""Contract test for GET /api/portfolio/status (T014)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_portfolio_status_shape(client: TestClient) -> None:
    """Response matches contract: 8 string fields, 1 int, 1 datetime."""
    response = client.get("/api/portfolio/status")
    assert response.status_code == 200
    data = response.json()

    # All required fields present
    for field in (
        "balance", "nav", "unrealized_pl", "drawdown_pct",
        "max_drawdown_pct", "cppi_multiplier", "aggregate_risk_pct",
    ):
        assert field in data, f"Missing field: {field}"
        assert isinstance(data[field], str), f"{field} should be string"

    assert "open_trade_count" in data
    assert isinstance(data["open_trade_count"], int)

    assert "updated_at" in data
    assert isinstance(data["updated_at"], str)  # ISO datetime string
