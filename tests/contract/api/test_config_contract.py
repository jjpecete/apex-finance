"""Contract test for config endpoints (T060)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_strategies_shape(client: TestClient) -> None:
    """Strategies response has 3 entries with id/name/type/parameters/regime_filter."""
    response = client.get("/api/config/strategies")
    assert response.status_code == 200
    data = response.json()
    assert "strategies" in data
    assert len(data["strategies"]) == 3

    for strat in data["strategies"]:
        for field in ("id", "name", "type", "parameters", "regime_filter"):
            assert field in strat, f"Missing: {field}"
        assert isinstance(strat["parameters"], dict)
        assert isinstance(strat["regime_filter"], list)


def test_trust_weights_shape(client: TestClient) -> None:
    """Trust weights has weights dict + adjustment_step + source."""
    response = client.get("/api/config/trust-weights")
    assert response.status_code == 200
    data = response.json()
    assert "weights" in data
    assert "adjustment_step" in data
    assert "source" in data
    assert isinstance(data["weights"], dict)

    for key in ("technical", "macro", "cross_asset", "sentiment"):
        assert key in data["weights"], f"Missing weight: {key}"
