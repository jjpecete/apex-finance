"""FRED / ALFRED API client for macroeconomic indicators.

Fetches economic time-series data from the Federal Reserve Bank of St. Louis
FRED API, including point-in-time correct vintage data via ALFRED.
"""

from __future__ import annotations

import threading
import time
from typing import Any, ClassVar

import requests
import structlog

logger = structlog.get_logger(__name__)


class _RateLimiter:
    """Simple thread-safe rate limiter -- at most 1 request per *interval* seconds."""

    def __init__(self, interval: float = 1.0) -> None:
        self._interval = interval
        self._last_call = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_call
            if elapsed < self._interval:
                time.sleep(self._interval - elapsed)
            self._last_call = time.monotonic()


class FredClient:
    """Client for the FRED / ALFRED REST API.

    Parameters
    ----------
    api_key:
        FRED API key (obtain from https://fred.stlouisfed.org/docs/api/api_key.html).
    """

    BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

    # Key macro indicator series IDs.
    MACRO_SERIES: ClassVar[dict[str, str]] = {
        "fed_funds_rate": "DFF",
        "us_cpi_yoy": "CPIAUCSL",
        "us_gdp_qoq": "GDP",
        "nfp": "PAYEMS",
    }

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        self._session = requests.Session()
        self._rate_limiter = _RateLimiter(interval=1.0)

        logger.info("fred_client_initialized")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get(self, params: dict[str, Any]) -> dict[str, Any]:
        """Execute a GET request against the FRED observations endpoint.

        Adds the ``api_key`` and ``file_type=json`` parameters
        automatically.  Respects the 1 req/s rate limit and raises on
        HTTP errors.
        """
        params = {
            **params,
            "api_key": self._api_key,
            "file_type": "json",
        }

        self._rate_limiter.wait()

        log = logger.bind(url=self.BASE_URL, params={k: v for k, v in params.items() if k != "api_key"})

        try:
            resp = self._session.get(self.BASE_URL, params=params, timeout=30)
        except requests.exceptions.RequestException:
            log.exception("fred_request_failed")
            raise

        if resp.status_code != 200:
            log.error(
                "fred_http_error",
                status=resp.status_code,
                body=resp.text,
            )
            resp.raise_for_status()

        log.debug("fred_request_ok", status=resp.status_code)
        return resp.json()  # type: ignore[no-any-return]

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fetch_series(
        self,
        series_id: str,
        limit: int = 10,
    ) -> list[dict]:
        """Fetch the latest observations for a FRED series.

        Parameters
        ----------
        series_id:
            FRED series identifier (e.g. ``"DFF"``, ``"CPIAUCSL"``).
        limit:
            Maximum number of most-recent observations to return.

        Returns
        -------
        list[dict]
            Each dict contains ``date`` and ``value`` keys (plus any
            other fields returned by FRED).  Observations whose value
            is the FRED missing-data marker ``"."`` are excluded.
        """
        params: dict[str, Any] = {
            "series_id": series_id,
            "sort_order": "desc",
            "limit": limit,
        }

        data = self._get(params)
        observations: list[dict] = [
            obs for obs in data.get("observations", []) if obs.get("value") != "."
        ]

        logger.info(
            "fred_series_fetched",
            series_id=series_id,
            requested=limit,
            returned=len(observations),
        )
        return observations

    def fetch_vintage(
        self,
        series_id: str,
        realtime_start: str,
        realtime_end: str,
    ) -> list[dict]:
        """Fetch ALFRED vintage (point-in-time) data for a series.

        This returns the data as it was known on the dates between
        *realtime_start* and *realtime_end*, which is essential for
        avoiding look-ahead bias in backtests.

        Parameters
        ----------
        series_id:
            FRED series identifier.
        realtime_start:
            Start of the real-time period (``"YYYY-MM-DD"``).
        realtime_end:
            End of the real-time period (``"YYYY-MM-DD"``).

        Returns
        -------
        list[dict]
            Observations with ``realtime_start``, ``realtime_end``,
            ``date``, and ``value`` fields.  Missing-data markers are
            excluded.
        """
        params: dict[str, Any] = {
            "series_id": series_id,
            "realtime_start": realtime_start,
            "realtime_end": realtime_end,
        }

        data = self._get(params)
        observations: list[dict] = [
            obs for obs in data.get("observations", []) if obs.get("value") != "."
        ]

        logger.info(
            "fred_vintage_fetched",
            series_id=series_id,
            realtime_start=realtime_start,
            realtime_end=realtime_end,
            returned=len(observations),
        )
        return observations

    def fetch_macro_indicators(self) -> dict:
        """Fetch the latest value for each key macro indicator.

        Indicators retrieved:
        * **fed_funds_rate** -- Federal Funds Effective Rate (DFF)
        * **us_cpi_yoy** -- Consumer Price Index for All Urban Consumers (CPIAUCSL)
        * **us_gdp_qoq** -- Gross Domestic Product (GDP)
        * **nfp** -- All Employees, Total Nonfarm (PAYEMS)

        Returns
        -------
        dict
            Keyed by indicator name (e.g. ``"fed_funds_rate"``).  Each
            value is a dict with ``series_id``, ``date``, and ``value``.
        """
        indicators: dict[str, Any] = {}

        for name, series_id in self.MACRO_SERIES.items():
            try:
                observations = self.fetch_series(series_id, limit=1)
                if observations:
                    latest = observations[0]
                    indicators[name] = {
                        "series_id": series_id,
                        "date": latest.get("date"),
                        "value": latest.get("value"),
                    }
                else:
                    logger.warning(
                        "fred_no_observations",
                        indicator=name,
                        series_id=series_id,
                    )
                    indicators[name] = {
                        "series_id": series_id,
                        "date": None,
                        "value": None,
                    }
            except requests.exceptions.RequestException:
                logger.exception(
                    "fred_indicator_fetch_failed",
                    indicator=name,
                    series_id=series_id,
                )
                indicators[name] = {
                    "series_id": series_id,
                    "date": None,
                    "value": None,
                }

        logger.info(
            "fred_macro_indicators_fetched",
            indicators=list(indicators.keys()),
        )
        return indicators
