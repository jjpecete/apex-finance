"""Integration test for market data (T036)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


def _make_candle():
    obj = MagicMock()
    obj.timestamp = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    obj.open = Decimal("1.08500")
    obj.high = Decimal("1.08700")
    obj.low = Decimal("1.08300")
    obj.close = Decimal("1.08600")
    obj.tick_volume = 1500
    return obj


def test_candles_returns_data(client: TestClient) -> None:
    """Candles endpoint returns seeded data."""
    candles = [_make_candle()]
    with patch("src.api.routers.market.get_candles", return_value=candles):
        response = client.get("/api/market/candles?pair=EUR_USD&timeframe=H4&count=1")
    assert response.status_code == 200
    data = response.json()
    assert len(data["data"]) == 1
    assert data["data"][0]["close"] == "1.08600"


def test_candles_empty(client: TestClient) -> None:
    """Candles returns empty list when no data."""
    with patch("src.api.routers.market.get_candles", return_value=[]):
        response = client.get("/api/market/candles")
    assert response.status_code == 200
    assert response.json()["data"] == []


def test_indicators(client: TestClient, mock_db_session) -> None:
    """Indicators returns technical data."""
    ind = MagicMock()
    ind.timestamp = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    ind.rsi_14 = Decimal("56.42")
    ind.macd_line = Decimal("0.000230")
    ind.macd_signal = Decimal("0.000180")
    ind.macd_histogram = Decimal("0.000050")
    ind.ema_50 = Decimal("1.08320")
    ind.ema_200 = Decimal("1.07850")
    ind.bb_upper = Decimal("1.09100")
    ind.bb_middle = Decimal("1.08500")
    ind.bb_lower = Decimal("1.07900")
    ind.bb_width = Decimal("0.011070")
    ind.atr_14 = Decimal("0.00650")
    ind.adx_14 = Decimal("28.50")
    ind.stoch_k = Decimal("62.15")
    ind.stoch_d = Decimal("58.90")
    mock_db_session.scalars.return_value.first.return_value = ind

    response = client.get("/api/market/indicators")
    assert response.status_code == 200
    data = response.json()
    assert data["indicators"]["rsi_14"] == "56.42"


def test_indicators_empty(client: TestClient, mock_db_session) -> None:
    """Indicators returns empty dict when no data."""
    mock_db_session.scalars.return_value.first.return_value = None
    response = client.get("/api/market/indicators")
    assert response.status_code == 200
    assert response.json()["indicators"] == {}


def test_regime(client: TestClient) -> None:
    """Regime returns current classification."""
    regime = MagicMock()
    regime.regime = "trending"
    regime.primary_confidence = Decimal("0.82")
    regime.adx_value = Decimal("28.50")
    regime.hmm_state = 1
    regime.detectors_agree = True
    regime.timestamp = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    with patch("src.api.routers.market.get_latest_regime", return_value=regime):
        response = client.get("/api/market/regime")
    assert response.status_code == 200
    data = response.json()
    assert data["regime"] == "trending"
    assert data["detectors_agree"] is True


def test_regime_unknown(client: TestClient) -> None:
    """Regime returns unknown when no data."""
    with patch("src.api.routers.market.get_latest_regime", return_value=None):
        response = client.get("/api/market/regime")
    assert response.status_code == 200
    assert response.json()["regime"] == "unknown"
