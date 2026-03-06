"""Integration tests for the FRED / ALFRED API client (T031).

Uses unittest.mock.patch to mock requests.Session.get, verifying
series fetching, macro indicator aggregation, and missing-data handling
without hitting the real FRED API.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.clients.fred import FredClient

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
def client() -> FredClient:
    """Create a FredClient with a test API key."""
    return FredClient(api_key="test-fred-api-key")


@pytest.fixture()
def series_response() -> dict:
    """FRED-style observations response for a single series."""
    return {
        "realtime_start": "2013-08-14",
        "realtime_end": "2013-08-14",
        "observation_start": "1776-07-04",
        "observation_end": "9999-12-31",
        "units": "lin",
        "output_type": 1,
        "file_type": "json",
        "order_by": "observation_date",
        "sort_order": "desc",
        "count": 5,
        "offset": 0,
        "limit": 10,
        "observations": [
            {"date": "2026-03-01", "value": "5.33"},
            {"date": "2026-02-28", "value": "5.33"},
            {"date": "2026-02-27", "value": "5.33"},
        ],
    }


@pytest.fixture()
def series_with_missing_response() -> dict:
    """FRED response with missing data markers (value = ".")."""
    return {
        "observations": [
            {"date": "2026-03-01", "value": "5.33"},
            {"date": "2026-02-28", "value": "."},   # missing
            {"date": "2026-02-27", "value": "5.32"},
            {"date": "2026-02-26", "value": "."},   # missing
            {"date": "2026-02-25", "value": "5.31"},
        ],
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestFredClientFetchSeries:
    """Tests for fetch_series."""

    @patch("src.clients.fred.requests.Session.get")
    def test_fetch_series(
        self,
        mock_get: MagicMock,
        client: FredClient,
        series_response: dict,
    ) -> None:
        """Mock FRED response and verify parsed observation data."""
        mock_get.return_value = _make_response(200, series_response)

        observations = client.fetch_series("DFF", limit=10)

        assert isinstance(observations, list)
        assert len(observations) == 3
        assert observations[0]["date"] == "2026-03-01"
        assert observations[0]["value"] == "5.33"

    @patch("src.clients.fred.requests.Session.get")
    def test_handles_missing_data(
        self,
        mock_get: MagicMock,
        client: FredClient,
        series_with_missing_response: dict,
    ) -> None:
        """FRED returns "." for missing values -- these should be excluded.

        The fixture has 5 observations, 2 with value=".".
        Only 3 valid observations should be returned.
        """
        mock_get.return_value = _make_response(200, series_with_missing_response)

        observations = client.fetch_series("CPIAUCSL", limit=10)

        assert len(observations) == 3, (
            f"Expected 3 valid observations (2 missing excluded), got {len(observations)}"
        )
        for obs in observations:
            assert obs["value"] != ".", "Missing data marker should be filtered"


@pytest.mark.integration
class TestFredClientFetchVintage:
    """Tests for fetch_vintage (ALFRED point-in-time data)."""

    @patch("src.clients.fred.requests.Session.get")
    def test_fetch_vintage_success(
        self,
        mock_get: MagicMock,
        client: FredClient,
    ) -> None:
        """Mock ALFRED vintage response and verify parsed observation data."""
        vintage_response = {
            "observations": [
                {
                    "realtime_start": "2025-01-01",
                    "realtime_end": "2025-03-31",
                    "date": "2024-12-01",
                    "value": "5.33",
                },
                {
                    "realtime_start": "2025-01-01",
                    "realtime_end": "2025-03-31",
                    "date": "2024-11-01",
                    "value": "5.33",
                },
                {
                    "realtime_start": "2025-01-01",
                    "realtime_end": "2025-03-31",
                    "date": "2024-10-01",
                    "value": ".",  # missing
                },
            ],
        }
        mock_get.return_value = _make_response(200, vintage_response)

        observations = client.fetch_vintage(
            "DFF",
            realtime_start="2025-01-01",
            realtime_end="2025-03-31",
        )

        assert isinstance(observations, list)
        # 3 observations, 1 missing -> 2 valid
        assert len(observations) == 2
        assert observations[0]["date"] == "2024-12-01"
        assert observations[0]["value"] == "5.33"

    @patch("src.clients.fred.requests.Session.get")
    def test_fetch_vintage_empty(
        self,
        mock_get: MagicMock,
        client: FredClient,
    ) -> None:
        """When no observations are returned, result should be an empty list."""
        mock_get.return_value = _make_response(200, {"observations": []})

        observations = client.fetch_vintage(
            "GDP",
            realtime_start="2020-01-01",
            realtime_end="2020-03-31",
        )

        assert observations == []

    @patch("src.clients.fred.requests.Session.get")
    def test_fetch_vintage_http_error(
        self,
        mock_get: MagicMock,
        client: FredClient,
    ) -> None:
        """HTTP errors from FRED should propagate as HTTPError."""
        mock_get.return_value = _make_response(
            400, {"error_message": "Bad Request"}
        )

        with pytest.raises(requests.HTTPError):
            client.fetch_vintage(
                "INVALID",
                realtime_start="2025-01-01",
                realtime_end="2025-03-31",
            )


@pytest.mark.integration
class TestFredClientFetchMacroIndicators:
    """Tests for fetch_macro_indicators."""

    @patch("src.clients.fred.requests.Session.get")
    def test_fetch_macro_indicators(
        self,
        mock_get: MagicMock,
        client: FredClient,
    ) -> None:
        """Verify all 4 macro indicators (DFF, CPIAUCSL, GDP, PAYEMS) are fetched.

        Each call to fetch_series triggers a GET request. We mock all of them
        to return valid data and check the output dict has all 4 keys.
        """
        # Each series call returns 1 observation
        mock_response = _make_response(200, {
            "observations": [
                {"date": "2026-03-01", "value": "5.33"},
            ],
        })
        mock_get.return_value = mock_response

        indicators = client.fetch_macro_indicators()

        assert isinstance(indicators, dict)

        expected_keys = {"fed_funds_rate", "us_cpi_yoy", "us_gdp_qoq", "nfp"}
        assert set(indicators.keys()) == expected_keys, (
            f"Expected keys {expected_keys}, got {set(indicators.keys())}"
        )

        for name, data in indicators.items():
            assert "series_id" in data, f"Missing series_id for {name}"
            assert "date" in data, f"Missing date for {name}"
            assert "value" in data, f"Missing value for {name}"
            assert data["value"] == "5.33", f"Unexpected value for {name}: {data['value']}"

    @patch("src.clients.fred.requests.Session.get")
    def test_fetch_macro_indicators_partial_failure(
        self,
        mock_get: MagicMock,
        client: FredClient,
    ) -> None:
        """If one series fails, others should still be populated.

        We make the first call succeed and subsequent calls raise an error.
        The failed indicators should have None values.
        """
        success_response = _make_response(200, {
            "observations": [{"date": "2026-03-01", "value": "5.33"}],
        })

        call_count = 0

        def side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return success_response
            raise requests.ConnectionError("Network error")

        mock_get.side_effect = side_effect

        indicators = client.fetch_macro_indicators()

        # Should still return all 4 keys
        assert len(indicators) == 4

        # At least the first one should have data
        has_data = sum(
            1 for v in indicators.values()
            if v.get("value") is not None
        )
        assert has_data >= 1, "At least one indicator should have data"
