"""Additional coverage tests for the OANDA client (clients/oanda.py).

Tests get_account_summary, get_open_trades, connection error retry,
and token bucket edge cases.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.clients.oanda import OandaClient, _TokenBucket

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
def client() -> OandaClient:
    return OandaClient(
        api_key="test-api-key",
        account_id="101-001-TEST-001",
        base_url="https://api-fxpractice.oanda.com/v3",
    )


# ---------------------------------------------------------------------------
# Tests: get_account_summary
# ---------------------------------------------------------------------------


class TestGetAccountSummary:
    """Tests for get_account_summary."""

    @patch("src.clients.oanda.requests.Session.request")
    def test_account_summary_success(
        self, mock_request: MagicMock, client: OandaClient
    ) -> None:
        """Should return the account dict from the response."""
        account_data = {
            "account": {
                "balance": "50000.0000",
                "unrealizedPL": "125.00",
                "NAV": "50125.00",
            }
        }
        mock_request.return_value = _make_response(200, account_data)

        result = client.get_account_summary()
        assert result["balance"] == "50000.0000"
        assert result["NAV"] == "50125.00"

    @patch("src.clients.oanda.requests.Session.request")
    def test_account_summary_no_account_key(
        self, mock_request: MagicMock, client: OandaClient
    ) -> None:
        """If 'account' key missing, should return the entire response dict."""
        data = {"balance": "50000.0000"}
        mock_request.return_value = _make_response(200, data)

        result = client.get_account_summary()
        assert result["balance"] == "50000.0000"


# ---------------------------------------------------------------------------
# Tests: get_open_trades
# ---------------------------------------------------------------------------


class TestGetOpenTrades:
    """Tests for get_open_trades."""

    @patch("src.clients.oanda.requests.Session.request")
    def test_open_trades_all(
        self, mock_request: MagicMock, client: OandaClient
    ) -> None:
        """Should return all open trades."""
        trades_data = {
            "trades": [
                {"id": "1001", "instrument": "EUR_USD", "currentUnits": "10000"},
                {"id": "1002", "instrument": "GBP_USD", "currentUnits": "5000"},
            ]
        }
        mock_request.return_value = _make_response(200, trades_data)

        trades = client.get_open_trades()
        assert len(trades) == 2
        assert trades[0]["id"] == "1001"

    @patch("src.clients.oanda.requests.Session.request")
    def test_open_trades_filtered_by_pair(
        self, mock_request: MagicMock, client: OandaClient
    ) -> None:
        """Should pass instrument filter in params."""
        mock_request.return_value = _make_response(200, {"trades": []})

        client.get_open_trades(pair="EUR_USD")

        call_kwargs = mock_request.call_args
        params = call_kwargs[1].get("params") or call_kwargs[0][2] if len(call_kwargs[0]) > 2 else call_kwargs[1].get("params", {})
        assert params.get("instrument") == "EUR_USD"

    @patch("src.clients.oanda.requests.Session.request")
    def test_open_trades_no_pair_filter(
        self, mock_request: MagicMock, client: OandaClient
    ) -> None:
        """Without pair filter, should not include instrument param."""
        mock_request.return_value = _make_response(200, {"trades": []})

        client.get_open_trades(pair=None)

        call_kwargs = mock_request.call_args
        params = call_kwargs[1].get("params") or {}
        assert "instrument" not in params


# ---------------------------------------------------------------------------
# Tests: Retry on connection error
# ---------------------------------------------------------------------------


class TestConnectionErrorRetry:
    """Tests for connection error retry logic."""

    @patch("src.clients.oanda.time.sleep")
    @patch("src.clients.oanda.requests.Session.request")
    def test_retry_on_connection_error(
        self, mock_request: MagicMock, mock_sleep: MagicMock, client: OandaClient
    ) -> None:
        """ConnectionError should be retried."""
        mock_request.side_effect = [
            requests.exceptions.ConnectionError("Network down"),
            _make_response(200, {"candles": []}),
        ]

        candles = client.fetch_candles("EUR_USD", "H1")
        assert isinstance(candles, list)
        assert mock_request.call_count == 2

    @patch("src.clients.oanda.time.sleep")
    @patch("src.clients.oanda.requests.Session.request")
    def test_connection_error_exhausts_retries(
        self, mock_request: MagicMock, mock_sleep: MagicMock, client: OandaClient
    ) -> None:
        """Repeated connection errors should exhaust retries."""
        mock_request.side_effect = requests.exceptions.ConnectionError("Network down")

        with pytest.raises(requests.exceptions.ConnectionError):
            client.fetch_candles("EUR_USD", "H1")

        assert mock_request.call_count == client.MAX_RETRIES


# ---------------------------------------------------------------------------
# Tests: Token bucket
# ---------------------------------------------------------------------------


class TestTokenBucket:
    """Tests for the _TokenBucket rate limiter."""

    def test_acquire_returns_immediately_with_tokens(self) -> None:
        """acquire should return immediately when tokens are available."""
        bucket = _TokenBucket(rate=100.0, capacity=100.0)
        # Should not block -- initial capacity is 100
        bucket.acquire()

    def test_multiple_acquires(self) -> None:
        """Multiple acquires within capacity should succeed."""
        bucket = _TokenBucket(rate=100.0, capacity=100.0)
        for _ in range(10):
            bucket.acquire()


# ---------------------------------------------------------------------------
# Tests: URL building
# ---------------------------------------------------------------------------


class TestURLBuilding:
    """Tests for internal URL construction."""

    def test_url_building(self, client: OandaClient) -> None:
        """_url should concatenate base_url and path."""
        url = client._url("/test/path")
        assert url == "https://api-fxpractice.oanda.com/v3/test/path"

    def test_url_no_trailing_slash(self) -> None:
        """Base URL trailing slash should be stripped."""
        c = OandaClient(
            api_key="k",
            account_id="a",
            base_url="https://example.com/v3/",
        )
        assert c._url("/path") == "https://example.com/v3/path"
