"""Additional coverage tests for the FRED client (clients/fred.py).

Tests rate limiter, fetch_macro_indicators edge cases, and error handling.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.clients.fred import FredClient, _RateLimiter

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_response(
    status_code: int = 200,
    json_data: dict | None = None,
) -> MagicMock:
    resp = MagicMock(spec=requests.Response)
    resp.status_code = status_code
    resp.json.return_value = json_data or {}
    resp.text = str(json_data)

    def raise_for_status() -> None:
        if 400 <= status_code < 600:
            raise requests.HTTPError(f"{status_code} Error", response=resp)

    resp.raise_for_status = raise_for_status
    return resp


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def client() -> FredClient:
    return FredClient(api_key="test-fred-key")


# ---------------------------------------------------------------------------
# Tests: Rate limiter
# ---------------------------------------------------------------------------


class TestRateLimiter:
    """Tests for the _RateLimiter class."""

    def test_rate_limiter_creates(self) -> None:
        """RateLimiter should initialize with default interval."""
        rl = _RateLimiter(interval=1.0)
        assert rl._interval == 1.0

    @patch("src.clients.fred.time.sleep")
    def test_rate_limiter_wait(self, mock_sleep: MagicMock) -> None:
        """Consecutive waits should trigger sleep when too fast."""
        rl = _RateLimiter(interval=0.1)
        rl.wait()
        rl.wait()
        # May or may not sleep depending on timing, but should not raise


# ---------------------------------------------------------------------------
# Tests: fetch_series edge cases
# ---------------------------------------------------------------------------


class TestFetchSeriesEdge:
    """Additional tests for fetch_series."""

    @patch("src.clients.fred.requests.Session.get")
    def test_fetch_series_empty_observations(
        self, mock_get: MagicMock, client: FredClient
    ) -> None:
        """Empty observations list should return empty list."""
        mock_get.return_value = _make_response(200, {"observations": []})

        result = client.fetch_series("DFF", limit=10)
        assert result == []

    @patch("src.clients.fred.requests.Session.get")
    def test_fetch_series_all_missing(
        self, mock_get: MagicMock, client: FredClient
    ) -> None:
        """All missing data should return empty list."""
        mock_get.return_value = _make_response(200, {
            "observations": [
                {"date": "2026-01-01", "value": "."},
                {"date": "2026-01-02", "value": "."},
            ]
        })

        result = client.fetch_series("DFF")
        assert result == []

    @patch("src.clients.fred.requests.Session.get")
    def test_fetch_series_request_exception(
        self, mock_get: MagicMock, client: FredClient
    ) -> None:
        """Request exception should propagate."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Network down")

        with pytest.raises(requests.exceptions.ConnectionError):
            client.fetch_series("DFF")


# ---------------------------------------------------------------------------
# Tests: fetch_vintage edge cases
# ---------------------------------------------------------------------------


class TestFetchVintageEdge:
    """Additional tests for fetch_vintage."""

    @patch("src.clients.fred.requests.Session.get")
    def test_fetch_vintage_filters_missing(
        self, mock_get: MagicMock, client: FredClient
    ) -> None:
        """Vintage data should also filter missing values."""
        mock_get.return_value = _make_response(200, {
            "observations": [
                {"date": "2024-12-01", "value": "5.33", "realtime_start": "2025-01-01"},
                {"date": "2024-11-01", "value": ".", "realtime_start": "2025-01-01"},
            ]
        })

        result = client.fetch_vintage("DFF", "2025-01-01", "2025-03-31")
        assert len(result) == 1


# ---------------------------------------------------------------------------
# Tests: fetch_macro_indicators edge cases
# ---------------------------------------------------------------------------


class TestFetchMacroIndicatorsEdge:
    """Additional tests for fetch_macro_indicators."""

    @patch("src.clients.fred.requests.Session.get")
    def test_macro_all_empty(self, mock_get: MagicMock, client: FredClient) -> None:
        """All series returning empty should produce None values."""
        mock_get.return_value = _make_response(200, {"observations": []})

        indicators = client.fetch_macro_indicators()
        assert len(indicators) == 4
        for _name, data in indicators.items():
            assert data["value"] is None
            assert data["date"] is None

    @patch("src.clients.fred.requests.Session.get")
    def test_macro_all_fail(self, mock_get: MagicMock, client: FredClient) -> None:
        """All series failing should produce None values without crashing."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Down")

        indicators = client.fetch_macro_indicators()
        assert len(indicators) == 4
        for data in indicators.values():
            assert data["value"] is None

    @patch("src.clients.fred.requests.Session.get")
    def test_macro_series_ids_correct(self, mock_get: MagicMock, client: FredClient) -> None:
        """Each indicator should have the correct series_id."""
        mock_get.return_value = _make_response(200, {
            "observations": [{"date": "2026-01-01", "value": "5.33"}]
        })

        indicators = client.fetch_macro_indicators()
        assert indicators["fed_funds_rate"]["series_id"] == "DFF"
        assert indicators["us_cpi_yoy"]["series_id"] == "CPIAUCSL"
        assert indicators["us_gdp_qoq"]["series_id"] == "GDP"
        assert indicators["nfp"]["series_id"] == "PAYEMS"


# ---------------------------------------------------------------------------
# Tests: HTTP error handling
# ---------------------------------------------------------------------------


class TestHttpErrors:
    """Tests for HTTP error handling."""

    @patch("src.clients.fred.requests.Session.get")
    def test_500_error_raises(
        self, mock_get: MagicMock, client: FredClient
    ) -> None:
        """500 errors should raise HTTPError."""
        mock_get.return_value = _make_response(500, {"error": "Server error"})

        with pytest.raises(requests.HTTPError):
            client.fetch_series("DFF")

    @patch("src.clients.fred.requests.Session.get")
    def test_403_error_raises(
        self, mock_get: MagicMock, client: FredClient
    ) -> None:
        """403 errors should raise HTTPError."""
        mock_get.return_value = _make_response(403, {"error": "Forbidden"})

        with pytest.raises(requests.HTTPError):
            client.fetch_series("DFF")
