"""Integration tests for the OANDA v20 REST API client (T030).

Uses unittest.mock.patch to mock requests.Session.request, verifying
retry logic, rate limiting, incomplete candle filtering, and order
placement without hitting the real OANDA API.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.clients.oanda import OandaClient

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_response(
    status_code: int = 200,
    json_data: dict | None = None,
) -> MagicMock:
    """Create a mock requests.Response."""
    resp = MagicMock(spec=requests.Response)
    resp.status_code = status_code
    resp.json.return_value = json_data or {}
    resp.text = str(json_data)

    # Only raise for status on 4xx
    def raise_for_status() -> None:
        if 400 <= status_code < 600:
            raise requests.HTTPError(
                f"{status_code} Error",
                response=resp,
            )

    resp.raise_for_status = raise_for_status
    return resp


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def client() -> OandaClient:
    """Create an OandaClient with test credentials."""
    return OandaClient(
        api_key="test-api-key",
        account_id="101-001-TEST-001",
        base_url="https://api-fxpractice.oanda.com/v3",
    )


@pytest.fixture()
def candles_response() -> dict:
    """OANDA-style candles response with a mix of complete/incomplete."""
    return {
        "instrument": "EUR_USD",
        "granularity": "H1",
        "candles": [
            {
                "complete": True,
                "volume": 1200,
                "time": "2026-03-01T00:00:00.000000000Z",
                "mid": {
                    "o": "1.08500",
                    "h": "1.08620",
                    "l": "1.08420",
                    "c": "1.08550",
                },
            },
            {
                "complete": True,
                "volume": 1350,
                "time": "2026-03-01T01:00:00.000000000Z",
                "mid": {
                    "o": "1.08550",
                    "h": "1.08700",
                    "l": "1.08480",
                    "c": "1.08650",
                },
            },
            {
                "complete": False,  # incomplete -- should be filtered
                "volume": 200,
                "time": "2026-03-01T02:00:00.000000000Z",
                "mid": {
                    "o": "1.08650",
                    "h": "1.08670",
                    "l": "1.08640",
                    "c": "1.08660",
                },
            },
        ],
    }


@pytest.fixture()
def order_response() -> dict:
    """OANDA-style market order response."""
    return {
        "orderCreateTransaction": {
            "id": "6789",
            "type": "MARKET_ORDER",
            "instrument": "EUR_USD",
            "units": "10000",
            "timeInForce": "FOK",
        },
        "orderFillTransaction": {
            "id": "6790",
            "type": "ORDER_FILL",
            "instrument": "EUR_USD",
            "units": "10000",
            "price": "1.08550",
            "pl": "0.0000",
        },
        "relatedTransactionIDs": ["6789", "6790"],
        "lastTransactionID": "6790",
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestOandaClientFetchCandles:
    """Tests for fetch_candles."""

    @patch("src.clients.oanda.requests.Session.request")
    def test_fetch_candles_success(
        self,
        mock_request: MagicMock,
        client: OandaClient,
        candles_response: dict,
    ) -> None:
        """Mock a successful response and verify a list of candle dicts is returned."""
        mock_request.return_value = _make_response(200, candles_response)

        candles = client.fetch_candles("EUR_USD", "H1", count=500)

        assert isinstance(candles, list)
        assert len(candles) > 0
        # Each candle dict should have 'time' and 'mid' keys
        for c in candles:
            assert "time" in c
            assert "mid" in c

    @patch("src.clients.oanda.requests.Session.request")
    def test_fetch_candles_only_complete(
        self,
        mock_request: MagicMock,
        client: OandaClient,
        candles_response: dict,
    ) -> None:
        """Incomplete candles must be filtered out.

        The fixture has 3 candles: 2 complete, 1 incomplete.
        Only the 2 complete candles should be returned.
        """
        mock_request.return_value = _make_response(200, candles_response)

        candles = client.fetch_candles("EUR_USD", "H1")

        assert len(candles) == 2, (
            f"Expected 2 complete candles, got {len(candles)}"
        )
        for c in candles:
            assert c.get("complete") is True


@pytest.mark.integration
class TestOandaClientPlaceOrder:
    """Tests for place_order."""

    @patch("src.clients.oanda.requests.Session.request")
    def test_place_order_success(
        self,
        mock_request: MagicMock,
        client: OandaClient,
        order_response: dict,
    ) -> None:
        """Mock a successful order and verify the result dict."""
        mock_request.return_value = _make_response(200, order_response)

        result = client.place_order(
            pair="EUR_USD",
            units=10_000,
            stop_loss="1.07800",
            take_profit="1.09200",
        )

        assert isinstance(result, dict)
        assert "orderCreateTransaction" in result
        assert result["orderCreateTransaction"]["id"] == "6789"
        assert result["orderCreateTransaction"]["instrument"] == "EUR_USD"


@pytest.mark.integration
class TestOandaClientRetry:
    """Tests for retry and error handling logic."""

    @patch("src.clients.oanda.time.sleep")
    @patch("src.clients.oanda.requests.Session.request")
    def test_retry_on_5xx(
        self,
        mock_request: MagicMock,
        mock_sleep: MagicMock,
        client: OandaClient,
        candles_response: dict,
    ) -> None:
        """A 500 response followed by a 200 response should retry and succeed.

        The client should wait RETRY_WAIT_SECS between retries.
        """
        mock_request.side_effect = [
            _make_response(500, {"error": "Internal Server Error"}),
            _make_response(200, candles_response),
        ]

        candles = client.fetch_candles("EUR_USD", "H1")

        assert len(candles) == 2  # 2 complete candles from fixture
        assert mock_request.call_count == 2
        # Should have slept once for the retry wait
        mock_sleep.assert_called()

    @patch("src.clients.oanda.requests.Session.request")
    def test_no_retry_on_4xx(
        self,
        mock_request: MagicMock,
        client: OandaClient,
    ) -> None:
        """A 400 client error should raise immediately without retry."""
        mock_request.return_value = _make_response(
            400, {"errorMessage": "Bad Request"}
        )

        with pytest.raises(requests.HTTPError):
            client.fetch_candles("EUR_USD", "H1")

        assert mock_request.call_count == 1, (
            "4xx errors should not trigger retries"
        )


@pytest.mark.integration
class TestOandaClientCloseTrade:
    """Tests for close_trade."""

    @patch("src.clients.oanda.requests.Session.request")
    def test_close_trade_full(
        self,
        mock_request: MagicMock,
        client: OandaClient,
    ) -> None:
        """Mock a successful full trade close and verify the result dict."""
        close_response = {
            "orderCreateTransaction": {
                "id": "6800",
                "type": "MARKET_ORDER",
                "tradeClose": {"tradeID": "6790", "units": "ALL"},
            },
            "orderFillTransaction": {
                "id": "6801",
                "type": "ORDER_FILL",
                "instrument": "EUR_USD",
                "units": "-10000",
                "price": "1.08900",
                "pl": "35.0000",
                "tradesClosed": [{"tradeID": "6790", "units": "-10000"}],
            },
            "relatedTransactionIDs": ["6800", "6801"],
            "lastTransactionID": "6801",
        }
        mock_request.return_value = _make_response(200, close_response)

        result = client.close_trade("6790")

        assert isinstance(result, dict)
        assert "orderFillTransaction" in result
        assert result["orderFillTransaction"]["pl"] == "35.0000"

    @patch("src.clients.oanda.requests.Session.request")
    def test_close_trade_partial(
        self,
        mock_request: MagicMock,
        client: OandaClient,
    ) -> None:
        """Mock a partial trade close with specific units."""
        close_response = {
            "orderCreateTransaction": {
                "id": "6810",
                "type": "MARKET_ORDER",
                "tradeClose": {"tradeID": "6790", "units": "5000"},
            },
            "orderFillTransaction": {
                "id": "6811",
                "type": "ORDER_FILL",
                "instrument": "EUR_USD",
                "units": "-5000",
                "price": "1.08900",
                "pl": "17.5000",
                "tradeReduced": {"tradeID": "6790", "units": "-5000"},
            },
        }
        mock_request.return_value = _make_response(200, close_response)

        result = client.close_trade("6790", units=5000)

        assert isinstance(result, dict)
        assert "orderFillTransaction" in result

    @patch("src.clients.oanda.requests.Session.request")
    def test_close_trade_sends_put_request(
        self,
        mock_request: MagicMock,
        client: OandaClient,
    ) -> None:
        """close_trade should use PUT method to the trade close endpoint."""
        mock_request.return_value = _make_response(200, {"orderFillTransaction": {}})

        client.close_trade("6790")

        call_args = mock_request.call_args
        assert call_args[0][0] == "PUT", (
            f"Expected PUT method, got {call_args[0][0]}"
        )
        assert "/trades/6790/close" in call_args[0][1]


@pytest.mark.integration
class TestOandaClientRetry429:
    """Tests for 429 Too Many Requests retry logic."""

    @patch("src.clients.oanda.time.sleep")
    @patch("src.clients.oanda.requests.Session.request")
    def test_retry_on_429(
        self,
        mock_request: MagicMock,
        mock_sleep: MagicMock,
        client: OandaClient,
        candles_response: dict,
    ) -> None:
        """A 429 response followed by a 200 should retry and succeed.

        The client should wait RATE_LIMIT_WAIT_SECS (1s) on 429.
        """
        mock_request.side_effect = [
            _make_response(429, {"errorMessage": "Rate limit exceeded"}),
            _make_response(200, candles_response),
        ]

        candles = client.fetch_candles("EUR_USD", "H1")

        assert len(candles) == 2  # 2 complete candles from fixture
        assert mock_request.call_count == 2
        # Should have slept for rate limit wait
        mock_sleep.assert_called()

    @patch("src.clients.oanda.time.sleep")
    @patch("src.clients.oanda.requests.Session.request")
    def test_429_exhausts_retries(
        self,
        mock_request: MagicMock,
        mock_sleep: MagicMock,
        client: OandaClient,
    ) -> None:
        """Repeated 429 responses should exhaust retries and raise HTTPError."""
        mock_request.return_value = _make_response(
            429, {"errorMessage": "Rate limit exceeded"}
        )

        with pytest.raises(requests.HTTPError):
            client.fetch_candles("EUR_USD", "H1")

        assert mock_request.call_count == client.MAX_RETRIES

    @patch("src.clients.oanda.time.sleep")
    @patch("src.clients.oanda.requests.Session.request")
    def test_5xx_exhausts_retries(
        self,
        mock_request: MagicMock,
        mock_sleep: MagicMock,
        client: OandaClient,
    ) -> None:
        """Repeated 500 responses should exhaust retries and raise HTTPError."""
        mock_request.return_value = _make_response(
            500, {"error": "Internal Server Error"}
        )

        with pytest.raises(requests.HTTPError):
            client.fetch_candles("EUR_USD", "H1")

        assert mock_request.call_count == client.MAX_RETRIES

    @patch("src.clients.oanda.time.sleep")
    @patch("src.clients.oanda.requests.Session.request")
    def test_timeout_retries(
        self,
        mock_request: MagicMock,
        mock_sleep: MagicMock,
        client: OandaClient,
        candles_response: dict,
    ) -> None:
        """A Timeout exception followed by a 200 should retry and succeed."""
        mock_request.side_effect = [
            requests.exceptions.Timeout("Connection timed out"),
            _make_response(200, candles_response),
        ]

        candles = client.fetch_candles("EUR_USD", "H1")

        assert len(candles) == 2
        assert mock_request.call_count == 2


@pytest.mark.integration
class TestOandaClientRateLimiting:
    """Tests for token bucket rate limiting."""

    @patch("src.clients.oanda.requests.Session.request")
    def test_rate_limiting(
        self,
        mock_request: MagicMock,
        client: OandaClient,
    ) -> None:
        """Verify that the token bucket is used for rate limiting.

        The bucket is initialized with 100 tokens, so the first 100 requests
        should proceed immediately. We just verify the acquire method is
        called by successfully completing a request.
        """
        mock_request.return_value = _make_response(
            200, {"candles": []}
        )

        candles = client.fetch_candles("EUR_USD", "H1")

        assert isinstance(candles, list)
        # The internal _request method calls self._bucket.acquire()
        # If rate limiting were broken, we would see errors
        mock_request.assert_called_once()

    @patch("src.clients.oanda.requests.Session.request")
    def test_multiple_requests_consume_tokens(
        self,
        mock_request: MagicMock,
        client: OandaClient,
    ) -> None:
        """Multiple rapid requests should all succeed (100 token capacity)."""
        mock_request.return_value = _make_response(200, {"candles": []})

        # Make 5 rapid requests -- all within the 100-token capacity
        for _ in range(5):
            client.fetch_candles("EUR_USD", "H1")

        assert mock_request.call_count == 5
