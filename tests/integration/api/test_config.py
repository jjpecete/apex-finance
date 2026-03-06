"""Integration test for config endpoints (T061)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_strategies_from_settings(client: TestClient) -> None:
    """Strategies match settings configuration."""
    response = client.get("/api/config/strategies")
    assert response.status_code == 200
    data = response.json()
    assert len(data["strategies"]) == 3

    ids = {s["id"] for s in data["strategies"]}
    assert ids == {"A", "B", "C"}

    # Check strategy A parameters come from settings
    strat_a = next(s for s in data["strategies"] if s["id"] == "A")
    assert strat_a["name"] == "Trend Following"
    assert strat_a["type"] == "trend_following"
    assert strat_a["parameters"]["ema_fast"] == 50


def test_trust_weights_from_orchestrator(client: TestClient) -> None:
    """Trust weights reflect orchestrator state."""
    response = client.get("/api/config/trust-weights")
    assert response.status_code == 200
    data = response.json()
    weights = data["weights"]
    assert weights["technical"] == "0.25"
    assert weights["macro"] == "0.35"
    assert float(data["adjustment_step"]) == 0.05
    assert data["source"] == "settings"  # _reflection is None
