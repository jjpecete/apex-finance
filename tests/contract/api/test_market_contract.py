"""Contract test for market endpoints (T035)."""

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


def _make_indicator():
    obj = MagicMock()
    obj.timestamp = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    obj.rsi_14 = Decimal("56.42")
    obj.macd_line = Decimal("0.000230")
    obj.macd_signal = Decimal("0.000180")
    obj.macd_histogram = Decimal("0.000050")
    obj.ema_50 = Decimal("1.08320")
    obj.ema_200 = Decimal("1.07850")
    obj.bb_upper = Decimal("1.09100")
    obj.bb_middle = Decimal("1.08500")
    obj.bb_lower = Decimal("1.07900")
    obj.bb_width = Decimal("0.011070")
    obj.atr_14 = Decimal("0.00650")
    obj.adx_14 = Decimal("28.50")
    obj.stoch_k = Decimal("62.15")
    obj.stoch_d = Decimal("58.90")
    return obj


def _make_regime():
    obj = MagicMock()
    obj.regime = "trending"
    obj.primary_confidence = Decimal("0.82")
    obj.adx_value = Decimal("28.50")
    obj.hmm_state = 1
    obj.detectors_agree = True
    obj.timestamp = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    return obj


def test_candles_response_shape(client: TestClient) -> None:
    """Candle response has pair, timeframe, data[]."""
    candle = _make_candle()
    with patch("src.api.routers.market.get_candles", return_value=[candle]):
        response = client.get("/api/market/candles?pair=EUR_USD&timeframe=H4&count=1")
    assert response.status_code == 200
    data = response.json()
    assert data["pair"] == "EUR_USD"
    assert data["timeframe"] == "H4"
    assert isinstance(data["data"], list)
    assert len(data["data"]) == 1
    bar = data["data"][0]
    for field in ("timestamp", "open", "high", "low", "close"):
        assert field in bar


def test_indicators_response_shape(client: TestClient, mock_db_session) -> None:
    """Indicator response has pair, timeframe, indicators dict."""
    ind = _make_indicator()
    mock_db_session.scalars.return_value.first.return_value = ind
    response = client.get("/api/market/indicators?pair=EUR_USD&timeframe=H4")
    assert response.status_code == 200
    data = response.json()
    assert data["pair"] == "EUR_USD"
    assert "indicators" in data
    assert isinstance(data["indicators"], dict)
    assert "rsi_14" in data["indicators"]


def test_regime_response_shape(client: TestClient) -> None:
    """Regime response has regime, confidence, adx_value, hmm_state, detectors_agree."""
    regime = _make_regime()
    with patch("src.api.routers.market.get_latest_regime", return_value=regime):
        response = client.get("/api/market/regime")
    assert response.status_code == 200
    data = response.json()
    assert data["regime"] == "trending"
    assert "confidence" in data
    assert "adx_value" in data
    assert "hmm_state" in data
    assert "detectors_agree" in data
