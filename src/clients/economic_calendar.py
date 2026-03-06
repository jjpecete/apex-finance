"""Economic calendar client using ForexFactory's free JSON feed.

Provides economic event data (title, country, impact, forecast, previous, actual)
from the ForexFactory calendar via the faireconomy.media JSON endpoint.
No API key required. Updated weekly with current week's events.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import requests
import structlog

logger = structlog.get_logger(__name__)

# ForexFactory calendar JSON feed (free, no auth required)
_CALENDAR_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"


class EconomicCalendarClient:
    """Client for ForexFactory economic calendar data.

    Fetches this week's economic events including impact level,
    forecast, previous, and actual values when available.
    """

    def __init__(self) -> None:
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "APEX-Trading-Platform/1.0",
        })
        self._cache: list[dict[str, Any]] = []
        self._cache_ts: float = 0.0
        self._cache_ttl: float = 600.0  # 10 minutes cache to avoid 429s

        logger.info("economic_calendar_client_initialized")

    def fetch_calendar(
        self,
        date: str | None = None,
        impact: str | None = None,
        country: str | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch economic calendar events.

        Parameters
        ----------
        date:
            Filter to a specific date (``"YYYY-MM-DD"``). If ``None``,
            returns all events for the current week.
        impact:
            Filter by impact level: ``"High"``, ``"Medium"``, ``"Low"``.
        country:
            Filter by currency/country code (e.g. ``"USD"``, ``"EUR"``).

        Returns
        -------
        list[dict]
            Each dict contains ``title``, ``country``, ``date``,
            ``impact``, ``forecast``, ``previous``.
        """
        events = self._get_events()

        if date:
            events = [e for e in events if e["date"].startswith(date)]

        if impact:
            events = [e for e in events if e.get("impact", "").lower() == impact.lower()]

        if country:
            events = [e for e in events if e.get("country", "").upper() == country.upper()]

        return events

    def fetch_today(self, impact: str | None = None) -> list[dict[str, Any]]:
        """Fetch today's economic events.

        Parameters
        ----------
        impact:
            Optional impact filter (``"High"``, ``"Medium"``, ``"Low"``).
        """
        from datetime import date as date_type

        today = date_type.today().isoformat()
        return self.fetch_calendar(date=today, impact=impact)

    def fetch_high_impact(self, date: str | None = None) -> list[dict[str, Any]]:
        """Fetch only high-impact events."""
        return self.fetch_calendar(date=date, impact="High")

    def _get_events(self) -> list[dict[str, Any]]:
        """Fetch and cache the weekly calendar feed with retry on 429."""
        import time

        now = time.monotonic()
        if self._cache and (now - self._cache_ts) < self._cache_ttl:
            return self._cache

        max_retries = 3
        for attempt in range(max_retries):
            try:
                resp = self._session.get(_CALENDAR_URL, timeout=15)
                if resp.status_code == 429:
                    wait = 2 ** (attempt + 1)  # 2, 4, 8 seconds
                    logger.warning("calendar_rate_limited", retry_in=wait, attempt=attempt + 1)
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                data = resp.json()

                if not isinstance(data, list):
                    logger.warning("calendar_unexpected_format", type=type(data).__name__)
                    return self._cache

                self._cache = data
                self._cache_ts = now
                logger.info("calendar_fetched", events_count=len(data))
                return data

            except requests.exceptions.HTTPError:
                if attempt < max_retries - 1:
                    continue
                logger.warning("calendar_fetch_failed_after_retries")
                return self._cache
            except Exception:
                logger.exception("calendar_fetch_failed")
                return self._cache

        return self._cache

    @staticmethod
    def parse_event_time(date_str: str) -> datetime | None:
        """Parse ForexFactory date string to datetime.

        The feed uses ISO 8601 format with timezone offset:
        ``"2026-03-05T08:30:00-05:00"``
        """
        try:
            return datetime.fromisoformat(date_str)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def parse_numeric(value: str) -> float | None:
        """Parse a ForexFactory value string like '51.7' or '0.3%' to float."""
        if not value or not value.strip():
            return None
        cleaned = value.strip().replace("%", "").replace("K", "e3").replace("M", "e6").replace("B", "e9")
        try:
            return float(cleaned)
        except ValueError:
            return None
