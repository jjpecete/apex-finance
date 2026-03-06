"""Finnhub API client for economic calendar events and news.

Provides access to Finnhub's economic calendar and general/forex news
endpoints, with rate limiting appropriate for the free tier (60 req/min).
"""

from __future__ import annotations

import threading
import time
from typing import Any

import requests
import structlog

logger = structlog.get_logger(__name__)


class _SlidingWindowLimiter:
    """Thread-safe sliding-window rate limiter.

    Allows at most *max_requests* calls within *window_seconds*.
    """

    def __init__(self, max_requests: int, window_seconds: float) -> None:
        self._max_requests = max_requests
        self._window = window_seconds
        self._timestamps: list[float] = []
        self._lock = threading.Lock()

    def wait(self) -> None:
        """Block until a request slot is available."""
        while True:
            with self._lock:
                now = time.monotonic()
                cutoff = now - self._window
                self._timestamps = [t for t in self._timestamps if t > cutoff]

                if len(self._timestamps) < self._max_requests:
                    self._timestamps.append(now)
                    return

                # Wait until the oldest entry in the window expires.
                wait_time = self._timestamps[0] - cutoff

            time.sleep(wait_time + 0.01)


class FinnhubClient:
    """Client for the Finnhub REST API (free tier).

    Parameters
    ----------
    api_key:
        Finnhub API token.
    """

    BASE_URL = "https://finnhub.io/api/v1"

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        self._session = requests.Session()
        # Free tier: 60 requests per minute.
        self._rate_limiter = _SlidingWindowLimiter(
            max_requests=60,
            window_seconds=60.0,
        )

        logger.info("finnhub_client_initialized")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """Execute a GET request against Finnhub.

        The API token is injected automatically as a query parameter.
        Respects the 60 req/min rate limit and raises on HTTP errors.
        """
        url = f"{self.BASE_URL}{path}"
        query_params: dict[str, Any] = {"token": self._api_key}
        if params:
            query_params.update(params)

        self._rate_limiter.wait()

        log = logger.bind(url=url, params={k: v for k, v in query_params.items() if k != "token"})

        try:
            resp = self._session.get(url, params=query_params, timeout=30)
        except requests.exceptions.RequestException:
            log.exception("finnhub_request_failed")
            raise

        if resp.status_code != 200:
            log.error(
                "finnhub_http_error",
                status=resp.status_code,
                body=resp.text,
            )
            resp.raise_for_status()

        log.debug("finnhub_request_ok", status=resp.status_code)
        return resp.json()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fetch_economic_calendar(
        self,
        from_date: str,
        to_date: str,
    ) -> list[dict]:
        """Fetch economic calendar events in a date range.

        Parameters
        ----------
        from_date:
            Start date (``"YYYY-MM-DD"``).
        to_date:
            End date (``"YYYY-MM-DD"``).

        Returns
        -------
        list[dict]
            Each dict represents a calendar event with fields such as
            ``country``, ``event``, ``time``, ``impact``, ``actual``,
            ``estimate`` (forecast), ``prev`` (previous), and ``unit``.
        """
        params = {
            "from": from_date,
            "to": to_date,
        }

        data = self._get("/calendar/economic", params=params)

        # Finnhub wraps calendar data under an "economicCalendar" key.
        events: list[dict] = []
        if isinstance(data, dict):
            events = data.get("economicCalendar", data.get("result", []))
            if isinstance(events, dict):
                events = events.get("result", [])
        elif isinstance(data, list):
            events = data

        logger.info(
            "finnhub_calendar_fetched",
            from_date=from_date,
            to_date=to_date,
            events_count=len(events),
        )
        return events

    def fetch_news(self, category: str = "forex") -> list[dict]:
        """Fetch recent news headlines.

        Parameters
        ----------
        category:
            News category.  Supported values include ``"general"``,
            ``"forex"``, ``"crypto"``, and ``"merger"``.

        Returns
        -------
        list[dict]
            Each dict contains ``headline``, ``source``, ``url``,
            ``summary``, ``datetime``, ``image``, etc.
        """
        params = {"category": category}

        data = self._get("/news", params=params)

        news: list[dict] = data if isinstance(data, list) else []

        logger.info(
            "finnhub_news_fetched",
            category=category,
            articles_count=len(news),
        )
        return news
