"""Unit tests for TwelveDataClient (RED — T009)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest

from src.clients.twelve_data import TwelveDataClient


@pytest.fixture
def client() -> TwelveDataClient:
    return TwelveDataClient(api_key="test-key", daily_limit=800)


def test_credit_counting(client: TwelveDataClient) -> None:
    """Each API call increments the credit counter."""
    assert client.credits_used_today == 0
    client._record_credit()
    assert client.credits_used_today == 1


def test_daily_limit_cutoff(client: TwelveDataClient) -> None:
    """Polling stops when credits approach the daily limit (750 safety margin)."""
    client._credits_used_today = 750
    assert client.should_stop_polling() is True


def test_daily_limit_under(client: TwelveDataClient) -> None:
    """Polling continues when credits are under safety margin."""
    client._credits_used_today = 100
    assert client.should_stop_polling() is False


def test_weekend_skip_friday_night(client: TwelveDataClient) -> None:
    """Polling skipped on Friday 22:00+ UTC (market closed)."""
    # Friday 23:00 UTC
    friday_night = datetime(2026, 3, 6, 23, 0, tzinfo=UTC)  # March 6 2026 is Friday
    assert client.is_weekend(friday_night) is True


def test_weekend_skip_saturday(client: TwelveDataClient) -> None:
    """Polling skipped on Saturday."""
    saturday = datetime(2026, 3, 7, 12, 0, tzinfo=UTC)
    assert client.is_weekend(saturday) is True


def test_weekend_skip_sunday_before_open(client: TwelveDataClient) -> None:
    """Polling skipped Sunday before 22:00 UTC."""
    sunday_morning = datetime(2026, 3, 8, 10, 0, tzinfo=UTC)
    assert client.is_weekend(sunday_morning) is True


def test_weekday_not_weekend(client: TwelveDataClient) -> None:
    """Normal weekday is not weekend."""
    wednesday = datetime(2026, 3, 4, 14, 0, tzinfo=UTC)
    assert client.is_weekend(wednesday) is False


def test_sunday_after_open(client: TwelveDataClient) -> None:
    """Sunday 22:00+ UTC is market open (not weekend)."""
    sunday_night = datetime(2026, 3, 8, 22, 30, tzinfo=UTC)
    assert client.is_weekend(sunday_night) is False


@patch("src.clients.twelve_data.TwelveDataClient._fetch_price")
def test_polling_start_stop(mock_fetch: MagicMock, client: TwelveDataClient) -> None:
    """Client tracks polling state."""
    assert client.is_polling is False
    client.start_polling()
    assert client.is_polling is True
    client.stop_polling()
    assert client.is_polling is False


def test_credit_reset_at_midnight(client: TwelveDataClient) -> None:
    """Credits reset when the date changes."""
    client._credits_used_today = 500
    client._credit_date = datetime(2026, 3, 4, tzinfo=UTC).date()
    # Simulate date change
    client._maybe_reset_credits(datetime(2026, 3, 5, 0, 1, tzinfo=UTC))
    assert client.credits_used_today == 0
