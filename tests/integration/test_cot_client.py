"""Integration tests for the CFTC COT report client (T112).

Uses unittest.mock.patch to mock requests.Session.get, verifying
Legacy and TFF report fetching, net speculative calculations, and
error handling without hitting the real CFTC Socrata API.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.clients.cot import COTClient

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_response(
    status_code: int = 200,
    json_data: dict | list | None = None,
) -> MagicMock:
    """Create a mock requests.Response."""
    resp = MagicMock(spec=requests.Response)
    resp.status_code = status_code
    resp.json.return_value = json_data if json_data is not None else []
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
def client() -> COTClient:
    """Create a COTClient with a test app token."""
    return COTClient(app_token="test-app-token", timeout=10)


@pytest.fixture()
def client_no_token() -> COTClient:
    """Create a COTClient without an app token."""
    return COTClient(app_token="", timeout=10)


@pytest.fixture()
def legacy_report_data() -> list[dict]:
    """Socrata-style Legacy COT report rows for Euro FX."""
    return [
        {
            "report_date_as_yyyy_mm_dd": "2026-02-25",
            "noncomm_positions_long_all": "180000",
            "noncomm_positions_short_all": "120000",
            "noncomm_postions_spread_all": "15000",
            "comm_positions_long_all": "200000",
            "comm_positions_short_all": "250000",
            "open_interest_all": "600000",
        },
        {
            "report_date_as_yyyy_mm_dd": "2026-02-18",
            "noncomm_positions_long_all": "175000",
            "noncomm_positions_short_all": "125000",
            "noncomm_postions_spread_all": "14000",
            "comm_positions_long_all": "195000",
            "comm_positions_short_all": "245000",
            "open_interest_all": "590000",
        },
    ]


@pytest.fixture()
def tff_report_data() -> list[dict]:
    """Socrata-style TFF report rows for Euro FX."""
    return [
        {
            "report_date_as_yyyy_mm_dd": "2026-02-25",
            "lev_money_positions_long_all": "95000",
            "lev_money_positions_short_all": "80000",
            "asset_mgr_positions_long_all": "120000",
            "asset_mgr_positions_short_all": "90000",
        },
        {
            "report_date_as_yyyy_mm_dd": "2026-02-18",
            "lev_money_positions_long_all": "92000",
            "lev_money_positions_short_all": "82000",
            "asset_mgr_positions_long_all": "118000",
            "asset_mgr_positions_short_all": "92000",
        },
    ]


# ---------------------------------------------------------------------------
# Tests: Legacy Report
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestCOTClientLegacyReport:
    """Tests for fetch_legacy_report."""

    @patch("src.clients.cot.requests.Session.get")
    def test_fetch_legacy_report_success(
        self,
        mock_get: MagicMock,
        client: COTClient,
        legacy_report_data: list[dict],
    ) -> None:
        """Mock Socrata response and verify parsed Legacy report data."""
        mock_get.return_value = _make_response(200, legacy_report_data)

        reports = client.fetch_legacy_report(instrument_code="099741", limit=52)

        assert isinstance(reports, list)
        assert len(reports) == 2

        report = reports[0]
        assert report["report_date"] == "2026-02-25"
        assert report["noncomm_long"] == 180000
        assert report["noncomm_short"] == 120000
        assert report["noncomm_spread"] == 15000
        assert report["comm_long"] == 200000
        assert report["comm_short"] == 250000
        assert report["open_interest"] == 600000

    @patch("src.clients.cot.requests.Session.get")
    def test_fetch_legacy_report_empty(
        self,
        mock_get: MagicMock,
        client: COTClient,
    ) -> None:
        """Empty API response should return empty list."""
        mock_get.return_value = _make_response(200, [])

        reports = client.fetch_legacy_report()

        assert reports == []

    @patch("src.clients.cot.requests.Session.get")
    def test_fetch_legacy_report_handles_missing_fields(
        self,
        mock_get: MagicMock,
        client: COTClient,
    ) -> None:
        """Rows with missing fields should use None for unparseable values."""
        sparse_data = [
            {
                "report_date_as_yyyy_mm_dd": "2026-02-25",
                "noncomm_positions_long_all": "180000",
                # Missing: noncomm_positions_short_all
            },
        ]
        mock_get.return_value = _make_response(200, sparse_data)

        reports = client.fetch_legacy_report()

        assert len(reports) == 1
        assert reports[0]["noncomm_long"] == 180000
        assert reports[0]["noncomm_short"] is None

    @patch("src.clients.cot.requests.Session.get")
    def test_fetch_legacy_report_includes_app_token(
        self,
        mock_get: MagicMock,
        client: COTClient,
    ) -> None:
        """Request params should include the app token when provided."""
        mock_get.return_value = _make_response(200, [])

        client.fetch_legacy_report()

        call_kwargs = mock_get.call_args
        params = call_kwargs.kwargs.get("params") or call_kwargs[1].get("params", {})
        assert params.get("$$app_token") == "test-app-token"

    @patch("src.clients.cot.requests.Session.get")
    def test_fetch_legacy_report_no_token(
        self,
        mock_get: MagicMock,
        client_no_token: COTClient,
    ) -> None:
        """Request params should not include app_token when empty."""
        mock_get.return_value = _make_response(200, [])

        client_no_token.fetch_legacy_report()

        call_kwargs = mock_get.call_args
        params = call_kwargs.kwargs.get("params") or call_kwargs[1].get("params", {})
        assert "$$app_token" not in params


# ---------------------------------------------------------------------------
# Tests: TFF Report
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestCOTClientTFFReport:
    """Tests for fetch_tff_report."""

    @patch("src.clients.cot.requests.Session.get")
    def test_fetch_tff_report_success(
        self,
        mock_get: MagicMock,
        client: COTClient,
        tff_report_data: list[dict],
    ) -> None:
        """Mock Socrata response and verify parsed TFF report data."""
        mock_get.return_value = _make_response(200, tff_report_data)

        reports = client.fetch_tff_report(instrument_code="099741", limit=52)

        assert isinstance(reports, list)
        assert len(reports) == 2

        report = reports[0]
        assert report["report_date"] == "2026-02-25"
        assert report["lev_money_long"] == 95000
        assert report["lev_money_short"] == 80000
        assert report["asset_mgr_long"] == 120000
        assert report["asset_mgr_short"] == 90000

    @patch("src.clients.cot.requests.Session.get")
    def test_fetch_tff_report_empty(
        self,
        mock_get: MagicMock,
        client: COTClient,
    ) -> None:
        """Empty TFF API response should return empty list."""
        mock_get.return_value = _make_response(200, [])

        reports = client.fetch_tff_report()

        assert reports == []


# ---------------------------------------------------------------------------
# Tests: Net Speculative Calculations
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestCOTClientCalculations:
    """Tests for static calculation methods."""

    def test_calculate_net_speculative(self) -> None:
        """Net speculative = noncomm_long - noncomm_short."""
        report = {
            "noncomm_long": 180000,
            "noncomm_short": 120000,
        }

        net_spec = COTClient.calculate_net_speculative(report)

        assert net_spec == 60000

    def test_calculate_net_speculative_negative(self) -> None:
        """Net speculative should be negative when shorts exceed longs."""
        report = {
            "noncomm_long": 100000,
            "noncomm_short": 150000,
        }

        net_spec = COTClient.calculate_net_speculative(report)

        assert net_spec == -50000

    def test_calculate_net_speculative_with_none(self) -> None:
        """Missing values should default to 0."""
        report = {
            "noncomm_long": None,
            "noncomm_short": None,
        }

        net_spec = COTClient.calculate_net_speculative(report)

        assert net_spec == 0

    def test_calculate_pct_52w_middle(self) -> None:
        """Percentile of a value in the middle of the history."""
        history = list(range(-50000, 50001, 1000))  # -50k to +50k
        net_spec = 0

        pct = COTClient.calculate_pct_52w(net_spec, history)

        # 0 is roughly at the 50th percentile
        assert 40.0 <= pct <= 60.0

    def test_calculate_pct_52w_at_max(self) -> None:
        """Percentile of the maximum value should be ~100%."""
        history = [10000, 20000, 30000, 40000, 50000]
        net_spec = 50000

        pct = COTClient.calculate_pct_52w(net_spec, history)

        assert pct == 100.0

    def test_calculate_pct_52w_at_min(self) -> None:
        """Percentile of the minimum value should be ~20% (1/5)."""
        history = [10000, 20000, 30000, 40000, 50000]
        net_spec = 10000

        pct = COTClient.calculate_pct_52w(net_spec, history)

        assert pct == 20.0

    def test_calculate_pct_52w_empty_history(self) -> None:
        """Empty history should return default 50.0."""
        pct = COTClient.calculate_pct_52w(10000, [])

        assert pct == 50.0


# ---------------------------------------------------------------------------
# Tests: Error Handling
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestCOTClientErrorHandling:
    """Tests for error handling."""

    @patch("src.clients.cot.requests.Session.get")
    def test_timeout_returns_empty_list(
        self,
        mock_get: MagicMock,
        client: COTClient,
    ) -> None:
        """Timeout should return an empty list, not raise."""
        mock_get.side_effect = requests.exceptions.Timeout("Request timed out")

        reports = client.fetch_legacy_report()

        assert reports == []

    @patch("src.clients.cot.requests.Session.get")
    def test_connection_error_returns_empty_list(
        self,
        mock_get: MagicMock,
        client: COTClient,
    ) -> None:
        """Connection error should return an empty list."""
        mock_get.side_effect = requests.exceptions.ConnectionError("Connection refused")

        reports = client.fetch_legacy_report()

        assert reports == []

    @patch("src.clients.cot.requests.Session.get")
    def test_http_error_returns_empty_list(
        self,
        mock_get: MagicMock,
        client: COTClient,
    ) -> None:
        """HTTP 500 should return an empty list."""
        mock_get.return_value = _make_response(500, {})

        reports = client.fetch_legacy_report()

        assert reports == []

    @patch("src.clients.cot.requests.Session.get")
    def test_non_list_response_returns_empty_list(
        self,
        mock_get: MagicMock,
        client: COTClient,
    ) -> None:
        """Non-list JSON response should be treated as an error."""
        resp = MagicMock(spec=requests.Response)
        resp.status_code = 200
        resp.json.return_value = {"error": "invalid request"}
        resp.raise_for_status = MagicMock()
        mock_get.return_value = resp

        reports = client.fetch_legacy_report()

        assert reports == []
