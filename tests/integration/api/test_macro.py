"""Integration test for macro data (T041)."""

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


def test_macro_context(client: TestClient) -> None:
    """Context returns all macro fields."""
    with patch("src.api.routers.macro.get_latest_macro") as mock_get:
        def side_effect(session, name, country):
            values = {
                "fed_funds_rate": "5.25",
                "ecb_deposit_rate": "4.00",
                "cpi_yoy": "3.20",
                "gdp_qoq": "2.10",
            }
            return _make_macro(name, values.get(name, "0"), country)
        mock_get.side_effect = side_effect
        response = client.get("/api/macro/context")
    assert response.status_code == 200
    data = response.json()
    assert data["fed_funds_rate"] is not None
    assert "5.25" in data["fed_funds_rate"]
    assert data["rate_differential"] is not None


def test_macro_context_empty(client: TestClient) -> None:
    """Context handles missing data gracefully."""
    with patch("src.api.routers.macro.get_latest_macro", return_value=None):
        response = client.get("/api/macro/context")
    assert response.status_code == 200
    data = response.json()
    assert data["fed_funds_rate"] is None


def test_calendar_events(client: TestClient, mock_db_session) -> None:
    """Calendar returns events for given date."""
    mock_db_session.scalars.return_value.all.return_value = []
    response = client.get("/api/macro/calendar?date=2026-03-01")
    assert response.status_code == 200
    data = response.json()
    assert data["date"] == "2026-03-01"
    assert isinstance(data["events"], list)


def test_news_paginated(client: TestClient, mock_db_session) -> None:
    """News returns paginated articles."""
    article = MagicMock()
    article.published_at = datetime(2026, 3, 1, 10, 0, tzinfo=UTC)
    article.headline = "ECB rate decision"
    article.summary = "ECB holds rates"
    article.source_name = "Reuters"
    article.sentiment_score = Decimal("0.15")

    mock_db_session.scalars.return_value.all.side_effect = [[article], [article]]
    response = client.get("/api/macro/news?offset=0&limit=10")
    assert response.status_code == 200
    data = response.json()
    assert len(data["data"]) == 1
    assert data["data"][0]["headline"] == "ECB rate decision"


def test_cot(client: TestClient) -> None:
    """COT returns positioning data."""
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
    assert data["net_speculative"] == 12500
    assert data["long_positions"] == 120000


def test_cot_empty(client: TestClient) -> None:
    """COT handles missing data."""
    with patch("src.api.routers.macro.get_latest_cot", return_value=None):
        response = client.get("/api/macro/cot")
    assert response.status_code == 200
    assert response.json()["report_date"] == ""


def test_sentiment(client: TestClient) -> None:
    """Sentiment returns positioning data."""
    sent = MagicMock()
    sent.pair = "EUR_USD"
    sent.long_pct = Decimal("42.50")
    sent.short_pct = Decimal("57.50")
    sent.total_positions = 15000
    sent.timestamp = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    with patch("src.api.routers.macro.get_latest_sentiment", return_value=sent):
        response = client.get("/api/macro/sentiment?pair=EUR_USD")
    assert response.status_code == 200
    data = response.json()
    assert data["long_pct"] == "42.50"
    assert data["total_positions"] == 15000
