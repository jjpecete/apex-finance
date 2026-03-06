"""Integration tests for the Myfxbook retail sentiment client (T112).

Uses unittest.mock.patch to mock requests.Session.get, verifying
login flow, session caching, sentiment fetching, and error handling
without hitting the real Myfxbook API.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.clients.myfxbook import MyfxbookClient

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

    def raise_for_status() -> None:
        if 400 <= status_code < 600:
            raise requests.HTTPError(f"{status_code} Error", response=resp)

    resp.raise_for_status = raise_for_status
    return resp


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def client() -> MyfxbookClient:
    """Create a MyfxbookClient with test credentials."""
    return MyfxbookClient(
        email="test@example.com",
        password="testpass123",
        timeout=10,
    )


@pytest.fixture()
def login_response() -> dict:
    """Myfxbook login success response."""
    return {
        "error": False,
        "message": "",
        "session": "abc123def456session",
    }


@pytest.fixture()
def login_error_response() -> dict:
    """Myfxbook login failure response."""
    return {
        "error": True,
        "message": "Invalid email or password",
    }


@pytest.fixture()
def sentiment_response() -> dict:
    """Myfxbook community outlook response with EURUSD data."""
    return {
        "error": False,
        "symbols": [
            {
                "name": "EURUSD",
                "shortPercentage": 57.5,
                "longPercentage": 42.5,
                "totalPositions": 15000,
            },
            {
                "name": "GBPUSD",
                "shortPercentage": 52.0,
                "longPercentage": 48.0,
                "totalPositions": 12000,
            },
            {
                "name": "USDJPY",
                "shortPercentage": 45.0,
                "longPercentage": 55.0,
                "totalPositions": 18000,
            },
        ],
    }


@pytest.fixture()
def sentiment_error_response() -> dict:
    """Myfxbook sentiment API error response."""
    return {
        "error": True,
        "message": "Session expired",
    }


# ---------------------------------------------------------------------------
# Tests: Login
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestMyfxbookClientLogin:
    """Tests for login and session management."""

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_login_success(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
    ) -> None:
        """Successful login should return and cache the session ID."""
        mock_get.return_value = _make_response(200, login_response)

        session_id = client.login()

        assert session_id == "abc123def456session"
        assert client._session_id == "abc123def456session"

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_login_cached(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
    ) -> None:
        """Second login call should return cached session without API call."""
        mock_get.return_value = _make_response(200, login_response)

        # First login
        session_id_1 = client.login()
        # Second login (should use cache)
        session_id_2 = client.login()

        assert session_id_1 == session_id_2
        # Only one API call should have been made
        assert mock_get.call_count == 1

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_login_api_error(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_error_response: dict,
    ) -> None:
        """Login failure from API (error=True) should raise RuntimeError."""
        mock_get.return_value = _make_response(200, login_error_response)

        with pytest.raises(RuntimeError, match="Myfxbook login failed"):
            client.login()

        assert client._session_id is None

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_login_timeout(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
    ) -> None:
        """Login timeout should raise RuntimeError."""
        mock_get.side_effect = requests.exceptions.Timeout("Timed out")

        with pytest.raises(RuntimeError, match="timed out"):
            client.login()

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_login_connection_error(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
    ) -> None:
        """Login connection error should raise RuntimeError."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Refused")

        with pytest.raises(RuntimeError, match="connection error"):
            client.login()

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_login_http_error(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
    ) -> None:
        """Login HTTP error should raise RuntimeError."""
        mock_get.return_value = _make_response(500, {})

        with pytest.raises(RuntimeError, match="HTTP error"):
            client.login()


# ---------------------------------------------------------------------------
# Tests: Fetch Sentiment
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestMyfxbookClientSentiment:
    """Tests for fetch_sentiment."""

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_fetch_sentiment_success(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
        sentiment_response: dict,
    ) -> None:
        """Successful sentiment fetch should return parsed pair data."""
        # First call: login, second call: sentiment
        mock_get.side_effect = [
            _make_response(200, login_response),
            _make_response(200, sentiment_response),
        ]

        result = client.fetch_sentiment("EURUSD")

        assert result["pair"] == "EURUSD"
        assert result["long_pct"] == 42.5
        assert result["short_pct"] == 57.5
        assert result["total_positions"] == 15000
        assert "error" not in result

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_fetch_sentiment_auto_login(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
        sentiment_response: dict,
    ) -> None:
        """fetch_sentiment should auto-login if no session is cached."""
        mock_get.side_effect = [
            _make_response(200, login_response),
            _make_response(200, sentiment_response),
        ]

        assert client._session_id is None

        result = client.fetch_sentiment("EURUSD")

        assert client._session_id is not None
        assert result["pair"] == "EURUSD"
        # Two API calls: login + sentiment
        assert mock_get.call_count == 2

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_fetch_sentiment_pair_not_found(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
        sentiment_response: dict,
    ) -> None:
        """Requesting a pair not in the response should return error dict."""
        mock_get.side_effect = [
            _make_response(200, login_response),
            _make_response(200, sentiment_response),
        ]

        result = client.fetch_sentiment("NZDUSD")

        assert result["pair"] == "NZDUSD"
        assert result["error"] == "pair_not_found"

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_fetch_sentiment_case_insensitive(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
        sentiment_response: dict,
    ) -> None:
        """Pair matching should be case-insensitive."""
        mock_get.side_effect = [
            _make_response(200, login_response),
            _make_response(200, sentiment_response),
        ]

        result = client.fetch_sentiment("eurusd")

        assert result["pair"] == "eurusd"
        assert "error" not in result

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_fetch_sentiment_session_expired(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
        sentiment_error_response: dict,
    ) -> None:
        """Expired session should invalidate cached session ID."""
        mock_get.side_effect = [
            _make_response(200, login_response),
            _make_response(200, sentiment_error_response),
        ]

        result = client.fetch_sentiment("EURUSD")

        assert "error" in result
        # Session should have been invalidated
        assert client._session_id is None

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_fetch_sentiment_timeout(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
    ) -> None:
        """Sentiment timeout should return error dict, not raise."""
        mock_get.side_effect = [
            _make_response(200, login_response),
            requests.exceptions.Timeout("Timed out"),
        ]

        result = client.fetch_sentiment("EURUSD")

        assert result["error"] == "timeout"

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_fetch_sentiment_connection_error(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
    ) -> None:
        """Sentiment connection error should return error dict."""
        mock_get.side_effect = [
            _make_response(200, login_response),
            requests.exceptions.ConnectionError("Refused"),
        ]

        result = client.fetch_sentiment("EURUSD")

        assert result["error"] == "connection_error"

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_fetch_sentiment_no_login_possible(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
    ) -> None:
        """If login fails, fetch_sentiment should return no_session error."""
        mock_get.side_effect = requests.exceptions.Timeout("Timed out")

        result = client.fetch_sentiment("EURUSD")

        assert result["error"] == "no_session"


# ---------------------------------------------------------------------------
# Tests: Logout
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestMyfxbookClientLogout:
    """Tests for logout."""

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_logout_success(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
    ) -> None:
        """Logout should clear the cached session ID."""
        # Login first
        mock_get.return_value = _make_response(200, login_response)
        client.login()
        assert client._session_id is not None

        # Logout
        mock_get.return_value = _make_response(200, {"error": False})
        client.logout()

        assert client._session_id is None

    def test_logout_no_session(self, client: MyfxbookClient) -> None:
        """Logout with no active session should be a no-op."""
        assert client._session_id is None

        client.logout()  # should not raise

        assert client._session_id is None

    @patch("src.clients.myfxbook.requests.Session.get")
    def test_logout_error_clears_session(
        self,
        mock_get: MagicMock,
        client: MyfxbookClient,
        login_response: dict,
    ) -> None:
        """Logout error should still clear the cached session ID."""
        # Login first
        mock_get.return_value = _make_response(200, login_response)
        client.login()

        # Logout with error
        mock_get.side_effect = requests.exceptions.ConnectionError("Refused")
        client.logout()

        assert client._session_id is None
