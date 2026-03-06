"""Contract test for macro endpoints (T040)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


def _make_macro(name, value, country="US"):
    obj = MagicMock()
    obj.date = date(2026, 3, 1)
    obj.indicator_name = name
    obj.value = Decimal(str(value))
    obj.country = country
    return obj


def test_macro_context_shape(client: TestClient) -> None:
    """Context response has all 7 macro fields."""
    with patch("src.api.routers.macro.get_latest_macro") as mock_get:
        mock_get.side_effect = lambda session, name, country: _make_macro(name, "5.25", country)
        response = client.get("/api/macro/context")
    assert response.status_code == 200
    data = response.json()
    for field in (
        "fed_funds_rate", "ecb_deposit_rate", "rate_differential",
        "us_cpi_yoy", "eu_cpi_yoy", "us_gdp_qoq", "eu_gdp_qoq",
    ):
        assert field in data, f"Missing: {field}"


def test_calendar_shape(client: TestClient, mock_db_session) -> None:
    """Calendar response has date and events[]."""
    mock_db_session.scalars.return_value.all.return_value = []
    response = client.get("/api/macro/calendar?date=2026-03-01")
    assert response.status_code == 200
    data = response.json()
    assert "date" in data
    assert "events" in data
    assert isinstance(data["events"], list)


def test_news_shape(client: TestClient, mock_db_session) -> None:
    """News response has data[] and pagination."""
    mock_db_session.scalars.return_value.all.return_value = []
    response = client.get("/api/macro/news")
    assert response.status_code == 200
    data = response.json()
    assert "data" in data
    assert "pagination" in data


def test_cot_shape(client: TestClient) -> None:
    """COT response has instrument, report_date, net_speculative."""
    cot = MagicMock()
    cot.instrument = "EURO_FX"
    cot.report_date = date(2026, 2, 25)
    cot.net_speculative = 12500
    cot.net_spec_pct_52w = Decimal("65.00")
    cot.noncomm_long = 120000
    cot.noncomm_short = 107500
    with patch("src.api.routers.macro.get_latest_cot", return_value=cot):
        response = client.get("/api/macro/cot")
    assert response.status_code == 200
    data = response.json()
    assert data["instrument"] == "EURO_FX"
    assert "net_speculative" in data
    assert "long_positions" in data
    assert "short_positions" in data


def test_sentiment_shape(client: TestClient) -> None:
    """Sentiment response has pair, long_pct, short_pct."""
    sent = MagicMock()
    sent.pair = "EUR_USD"
    sent.long_pct = Decimal("42.50")
    sent.short_pct = Decimal("57.50")
    sent.total_positions = 15000
    sent.timestamp = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    with patch("src.api.routers.macro.get_latest_sentiment", return_value=sent):
        response = client.get("/api/macro/sentiment")
    assert response.status_code == 200
    data = response.json()
    assert data["pair"] == "EUR_USD"
    assert "long_pct" in data
    assert "short_pct" in data
