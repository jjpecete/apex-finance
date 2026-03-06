"""Integration tests for the ECB Statistical Data Warehouse client (T112).

Uses unittest.mock.patch to mock requests.Session.get, verifying
SDMX-JSON parsing, rate limiting, and error handling without hitting
the real ECB API.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.clients.ecb import ECBClient

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_response(
    status_code: int = 200,
    json_data: dict | None = None,
    raise_on_error: bool = True,
) -> MagicMock:
    """Create a mock requests.Response."""
    resp = MagicMock(spec=requests.Response)
    resp.status_code = status_code
    resp.json.return_value = json_data or {}
    resp.text = str(json_data)

    def raise_for_status() -> None:
        if 400 <= status_code < 600:
            exc = requests.HTTPError(f"{status_code} Error", response=resp)
            raise exc

    resp.raise_for_status = raise_for_status
    return resp


def _make_sdmx_response(
    dates: list[str],
    values: list[float],
    series_key: str = "0:0:0:0:0:0:0",
    freq_dim_id: str = "FREQ",
    freq_dim_name: str = "Monthly",
) -> dict:
    """Build a minimal ECB SDMX-JSON response for testing."""
    observations = {}
    period_values = []
    for i, (d, v) in enumerate(zip(dates, values, strict=False)):
        observations[str(i)] = [v]
        period_values.append({"id": d, "name": d})

    return {
        "dataSets": [
            {
                "series": {
                    series_key: {
                        "observations": observations,
                    }
                }
            }
        ],
        "structure": {
            "dimensions": {
                "observation": [
                    {
                        "id": "TIME_PERIOD",
                        "values": period_values,
                    }
                ],
                "series": [
                    {
                        "id": freq_dim_id,
                        "values": [{"name": freq_dim_name}],
                    }
                ],
            }
        },
    }


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def client() -> ECBClient:
    """Create an ECBClient with default settings."""
    return ECBClient(timeout=10)


@pytest.fixture()
def deposit_rate_response() -> dict:
    """ECB deposit facility rate SDMX-JSON response."""
    return _make_sdmx_response(
        dates=["2025-12", "2026-01", "2026-02"],
        values=[3.75, 3.50, 3.50],
        series_key="0:0:0:0:0:0:0",
    )


@pytest.fixture()
def hicp_response() -> dict:
    """ECB HICP SDMX-JSON response."""
    return _make_sdmx_response(
        dates=["2025-10", "2025-11", "2025-12"],
        values=[2.1, 2.3, 2.4],
    )


@pytest.fixture()
def yields_response() -> dict:
    """ECB government bond yields SDMX-JSON response."""
    return _make_sdmx_response(
        dates=["2026-02-01", "2026-02-02", "2026-02-03"],
        values=[2.45, 2.47, 2.50],
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestECBClientFetchDepositRate:
    """Tests for fetch_deposit_rate."""

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_fetch_deposit_rate_success(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
        deposit_rate_response: dict,
    ) -> None:
        """Mock ECB response and verify parsed dates and values."""
        mock_get.return_value = _make_response(200, deposit_rate_response)

        result = client.fetch_deposit_rate()

        assert "dates" in result
        assert "values" in result
        assert len(result["dates"]) == 3
        assert len(result["values"]) == 3
        assert result["dates"][0] == "2025-12"
        assert result["values"][0] == 3.75
        assert result["values"][-1] == 3.50

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_fetch_deposit_rate_has_metadata(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
        deposit_rate_response: dict,
    ) -> None:
        """Response should include metadata dict."""
        mock_get.return_value = _make_response(200, deposit_rate_response)

        result = client.fetch_deposit_rate()

        assert "metadata" in result
        assert isinstance(result["metadata"], dict)


@pytest.mark.integration
class TestECBClientFetchHICP:
    """Tests for fetch_hicp."""

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_fetch_hicp_success(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
        hicp_response: dict,
    ) -> None:
        """Mock HICP response and verify parsed data."""
        mock_get.return_value = _make_response(200, hicp_response)

        result = client.fetch_hicp()

        assert len(result["dates"]) == 3
        assert result["values"][-1] == 2.4

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_fetch_hicp_with_country(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
        hicp_response: dict,
    ) -> None:
        """fetch_hicp should accept a country parameter."""
        mock_get.return_value = _make_response(200, hicp_response)

        result = client.fetch_hicp(country="DE")

        assert len(result["dates"]) == 3
        # Verify the URL contains the country code
        call_args = mock_get.call_args
        url = call_args[0][0] if call_args[0] else call_args.kwargs.get("url", "")
        assert "DE" in url


@pytest.mark.integration
class TestECBClientFetchYields:
    """Tests for fetch_yields."""

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_fetch_yields_success(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
        yields_response: dict,
    ) -> None:
        """Mock yields response and verify parsed data."""
        mock_get.return_value = _make_response(200, yields_response)

        result = client.fetch_yields(maturity="10Y")

        assert len(result["dates"]) == 3
        assert result["values"][0] == 2.45


@pytest.mark.integration
class TestECBClientErrorHandling:
    """Tests for error handling."""

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_timeout_returns_error_dict(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
    ) -> None:
        """Timeout should return a dict with an 'error' key, not raise."""
        mock_get.side_effect = requests.exceptions.Timeout("Request timed out")

        result = client.fetch_deposit_rate()

        assert result["error"] == "timeout"
        assert result["dates"] == []
        assert result["values"] == []

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_connection_error_returns_error_dict(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
    ) -> None:
        """Connection error should return a dict with an 'error' key."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection refused")

        result = client.fetch_deposit_rate()

        assert result["error"] == "connection_error"
        assert result["dates"] == []

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_http_error_returns_error_dict(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
    ) -> None:
        """HTTP 404 should return a dict with an 'error' key."""
        mock_get.return_value = _make_response(404, {})

        result = client.fetch_deposit_rate()

        assert "error" in result
        assert "404" in result["error"]

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_parse_error_returns_error_dict(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
    ) -> None:
        """Malformed JSON that fails SDMX parsing should return error dict."""
        mock_get.return_value = _make_response(200, {"unexpected": "format"})

        result = client.fetch_deposit_rate()

        assert result["error"] == "parse_error"
        assert result["dates"] == []


@pytest.mark.integration
class TestECBClientThrottling:
    """Tests for rate limiting / throttling."""

    @patch("src.clients.ecb.time.sleep")
    @patch("src.clients.ecb.time.monotonic")
    @patch("src.clients.ecb.requests.Session.get")
    def test_throttle_enforces_minimum_gap(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        mock_sleep: MagicMock,
    ) -> None:
        """Two rapid requests should trigger a sleep for throttling."""
        # First request: monotonic returns 0.0 (last_request_ts init is 0.0)
        # then 0.5 for elapsed check on 2nd request
        mock_monotonic.side_effect = [
            0.0,   # throttle elapsed check (1st request)
            1.0,   # set _last_request_ts (1st request)
            1.3,   # throttle elapsed check (2nd request)
            2.0,   # set _last_request_ts (2nd request)
        ]

        response_data = _make_sdmx_response(["2026-01"], [3.50])
        mock_get.return_value = _make_response(200, response_data)

        client = ECBClient(timeout=10)
        client.fetch_deposit_rate()
        client.fetch_main_refinancing_rate()

        # Should have called sleep because elapsed < 1.0 on the second call
        mock_sleep.assert_called()


@pytest.mark.integration
class TestECBClientOtherEndpoints:
    """Tests for remaining ECB endpoints."""

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_fetch_unemployment(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
    ) -> None:
        """fetch_unemployment should parse SDMX response correctly."""
        response_data = _make_sdmx_response(
            dates=["2025-10", "2025-11"],
            values=[6.3, 6.2],
        )
        mock_get.return_value = _make_response(200, response_data)

        result = client.fetch_unemployment()

        assert len(result["dates"]) == 2
        assert result["values"][1] == 6.2

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_fetch_gdp(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
    ) -> None:
        """fetch_gdp should parse SDMX response correctly."""
        response_data = _make_sdmx_response(
            dates=["2025-Q3", "2025-Q4"],
            values=[0.3, 0.2],
        )
        mock_get.return_value = _make_response(200, response_data)

        result = client.fetch_gdp()

        assert len(result["dates"]) == 2

    @patch("src.clients.ecb.time.monotonic", side_effect=[0.0, 2.0])
    @patch("src.clients.ecb.requests.Session.get")
    def test_fetch_eurusd_ref_rate(
        self,
        mock_get: MagicMock,
        mock_monotonic: MagicMock,
        client: ECBClient,
    ) -> None:
        """fetch_eurusd_ref_rate should parse SDMX response correctly."""
        response_data = _make_sdmx_response(
            dates=["2026-02-28", "2026-03-01"],
            values=[1.0850, 1.0870],
        )
        mock_get.return_value = _make_response(200, response_data)

        result = client.fetch_eurusd_ref_rate()

        assert len(result["dates"]) == 2
        assert result["values"][0] == 1.0850
