"""Twelve Data REST API client with rate limiting and smart polling."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


class TwelveDataClient:
    """Wrapper around the Twelve Data SDK with credit tracking and weekend skip."""

    def __init__(
        self,
        api_key: str,
        daily_limit: int = 800,
        poll_interval: int = 8,
    ) -> None:
        self._api_key = api_key
        self._daily_limit = daily_limit
        self._safety_margin = int(daily_limit * 0.9375)  # 750 for 800 limit
        self._poll_interval = poll_interval
        self._credits_used_today: int = 0
        self._credit_date: date = datetime.now(UTC).date()
        self._is_polling = False
        self._td: Any = None

        if api_key:
            try:
                from twelvedata import TDClient

                self._td = TDClient(apikey=api_key)
            except ImportError:
                logger.warning("twelvedata_sdk_not_available")

    def _record_credit(self) -> None:
        """Record one API credit used."""
        self._maybe_reset_credits(datetime.now(UTC))
        self._credits_used_today += 1

    def _maybe_reset_credits(self, now: datetime) -> None:
        """Reset credit counter at midnight UTC."""
        today = now.date()
        if today != self._credit_date:
            self._credits_used_today = 0
            self._credit_date = today

    @property
    def credits_used_today(self) -> int:
        """Number of API credits used today."""
        return self._credits_used_today

    def should_stop_polling(self) -> bool:
        """Check if we should stop polling due to rate limits."""
        return self._credits_used_today >= self._safety_margin

    @staticmethod
    def is_weekend(dt: datetime) -> bool:
        """Check if market is closed (Fri 22:00 UTC - Sun 22:00 UTC)."""
        weekday = dt.weekday()  # 0=Mon, 4=Fri, 5=Sat, 6=Sun
        hour = dt.hour

        if weekday == 4 and hour >= 22:  # Friday 22:00+
            return True
        if weekday == 5:  # Saturday (all day)
            return True
        return weekday == 6 and hour < 22  # Sunday before 22:00

    @property
    def is_polling(self) -> bool:
        """Whether the client is currently polling."""
        return self._is_polling

    def start_polling(self) -> None:
        """Mark polling as active."""
        self._is_polling = True

    def stop_polling(self) -> None:
        """Mark polling as stopped."""
        self._is_polling = False

    def _fetch_price(self, symbol: str = "EUR/USD") -> dict[str, Any] | None:
        """Fetch current price synchronously from Twelve Data."""
        if self._td is None:
            return None
        try:
            ts = self._td.price(symbol=symbol)
            data = ts.as_json()
            self._record_credit()
            return data
        except Exception:
            logger.exception("twelve_data_price_fetch_failed")
            return None

    async def get_price(self, symbol: str = "EUR/USD") -> dict[str, Any] | None:
        """Async wrapper for price fetch using asyncio.to_thread."""
        now = datetime.now(UTC)
        if self.is_weekend(now):
            logger.debug("twelve_data_skip_weekend")
            return None
        if self.should_stop_polling():
            logger.warning("twelve_data_daily_limit_reached", credits=self._credits_used_today)
            return None
        return await asyncio.to_thread(self._fetch_price, symbol)

    async def get_time_series(
        self,
        symbol: str = "EUR/USD",
        interval: str = "4h",
        outputsize: int = 100,
    ) -> list[dict[str, Any]]:
        """Fetch OHLCV time series data."""
        if self._td is None:
            return []

        def _fetch() -> list[dict[str, Any]]:
            ts = self._td.time_series(
                symbol=symbol,
                interval=interval,
                outputsize=outputsize,
            )
            self._record_credit()
            return ts.as_json()

        try:
            return await asyncio.to_thread(_fetch)
        except Exception:
            logger.exception("twelve_data_time_series_failed")
            return []

    @property
    def last_price(self) -> Decimal | None:
        """Most recent fetched price (placeholder for cache)."""
        return None
