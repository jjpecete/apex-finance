"""OANDA v20 REST API client for EUR/USD paper trading.

Implements direct HTTP calls against the OANDA v20 REST API with token-bucket
rate limiting (100 req/s) and automatic retry logic for transient failures.
"""

from __future__ import annotations

import threading
import time
from typing import Any

import requests
import structlog

logger = structlog.get_logger(__name__)


class _TokenBucket:
    """Simple thread-safe token-bucket rate limiter."""

    def __init__(self, rate: float, capacity: float) -> None:
        self._rate = rate
        self._capacity = capacity
        self._tokens = capacity
        self._last_refill = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        """Block until a token is available."""
        while True:
            with self._lock:
                now = time.monotonic()
                elapsed = now - self._last_refill
                self._tokens = min(self._capacity, self._tokens + elapsed * self._rate)
                self._last_refill = now

                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return

            # Not enough tokens -- sleep briefly and retry.
            time.sleep(0.01)


class OandaClient:
    """Client for the OANDA v20 REST API.

    Parameters
    ----------
    api_key:
        OANDA API bearer token.
    account_id:
        OANDA account identifier (e.g. ``"101-004-XXXXXXXX-001"``).
    base_url:
        Base URL for the OANDA v20 API.  Defaults to the practice
        (paper-trading) endpoint.
    """

    DEFAULT_BASE_URL = "https://api-fxpractice.oanda.com/v3"
    MAX_RETRIES = 5
    RETRY_WAIT_SECS = 60.0
    RATE_LIMIT_WAIT_SECS = 1.0

    def __init__(
        self,
        api_key: str,
        account_id: str,
        base_url: str = DEFAULT_BASE_URL,
    ) -> None:
        self._api_key = api_key
        self._account_id = account_id
        self._base_url = base_url.rstrip("/")

        self._session = requests.Session()
        self._session.headers.update(
            {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept-Datetime-Format": "RFC3339",
            }
        )

        # 100 requests/second token-bucket rate limiter.
        self._bucket = _TokenBucket(rate=100.0, capacity=100.0)

        logger.info(
            "oanda_client_initialized",
            account_id=account_id,
            base_url=self._base_url,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _url(self, path: str) -> str:
        """Build a full URL from a relative *path*."""
        return f"{self._base_url}{path}"

    def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute an HTTP request with rate limiting and retry logic.

        Retry policy
        ------------
        * **5xx / timeout** -- wait 60 s, retry up to 5 times.
        * **429 Too Many Requests** -- wait 1 s, then retry (counts toward
          the 5-retry cap).
        * **4xx (except 429)** -- raise immediately, no retry.
        """
        url = self._url(path)

        for attempt in range(1, self.MAX_RETRIES + 1):
            self._bucket.acquire()

            log = logger.bind(
                method=method,
                url=url,
                attempt=attempt,
            )

            try:
                resp = self._session.request(
                    method,
                    url,
                    params=params,
                    json=json_body,
                    timeout=30,
                )
            except requests.exceptions.Timeout:
                log.warning("oanda_request_timeout")
                if attempt < self.MAX_RETRIES:
                    time.sleep(self.RETRY_WAIT_SECS)
                    continue
                raise
            except requests.exceptions.ConnectionError:
                log.warning("oanda_connection_error")
                if attempt < self.MAX_RETRIES:
                    time.sleep(self.RETRY_WAIT_SECS)
                    continue
                raise

            if resp.status_code == 429:
                log.warning("oanda_rate_limited", status=429)
                if attempt < self.MAX_RETRIES:
                    time.sleep(self.RATE_LIMIT_WAIT_SECS)
                    continue
                resp.raise_for_status()

            if 500 <= resp.status_code < 600:
                log.warning("oanda_server_error", status=resp.status_code)
                if attempt < self.MAX_RETRIES:
                    time.sleep(self.RETRY_WAIT_SECS)
                    continue
                resp.raise_for_status()

            # Any other 4xx -- fail immediately.
            if 400 <= resp.status_code < 500:
                log.error(
                    "oanda_client_error",
                    status=resp.status_code,
                    body=resp.text,
                )
                resp.raise_for_status()

            log.debug("oanda_request_ok", status=resp.status_code)
            return resp.json()  # type: ignore[no-any-return]

        # Should be unreachable, but satisfy the type checker.
        raise RuntimeError("Exhausted retries without raising")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fetch_candles(
        self,
        pair: str,
        timeframe: str,
        count: int = 500,
    ) -> list[dict]:
        """Fetch candlestick data for *pair*.

        Parameters
        ----------
        pair:
            Instrument name (e.g. ``"EUR_USD"``).
        timeframe:
            Candle granularity (e.g. ``"M1"``, ``"H1"``, ``"D"``).
        count:
            Number of candles to request (max 5000).

        Returns
        -------
        list[dict]
            Only **complete** candles are returned.  Each dict contains
            ``time``, ``volume``, ``mid``, ``bid``, ``ask`` with OHLC
            sub-dicts whose prices are 5-decimal-place strings.
        """
        path = f"/accounts/{self._account_id}/instruments/{pair}/candles"
        params = {
            "granularity": timeframe,
            "count": count,
            "price": "MBA",
        }

        data = self._request("GET", path, params=params)
        candles: list[dict] = [c for c in data.get("candles", []) if c.get("complete")]

        logger.info(
            "oanda_candles_fetched",
            pair=pair,
            timeframe=timeframe,
            requested=count,
            returned=len(candles),
        )
        return candles

    def get_account_summary(self) -> dict:
        """Return the account summary for the configured account.

        Returns
        -------
        dict
            The ``account`` object from the OANDA response, containing
            fields such as ``balance``, ``unrealizedPL``, ``NAV``, etc.
        """
        path = f"/accounts/{self._account_id}/summary"
        data = self._request("GET", path)

        summary: dict = data.get("account", data)
        logger.info(
            "oanda_account_summary",
            balance=summary.get("balance"),
            nav=summary.get("NAV"),
            unrealized_pl=summary.get("unrealizedPL"),
        )
        return summary

    def place_order(
        self,
        pair: str,
        units: int,
        stop_loss: str,
        take_profit: str,
    ) -> dict:
        """Place a market order with stop-loss and take-profit.

        Parameters
        ----------
        pair:
            Instrument name (e.g. ``"EUR_USD"``).
        units:
            Signed integer -- positive for a long position, negative for
            short.
        stop_loss:
            Stop-loss price as a 5-decimal string (e.g. ``"1.08500"``).
        take_profit:
            Take-profit price as a 5-decimal string (e.g. ``"1.09500"``).

        Returns
        -------
        dict
            The full order response from OANDA (contains
            ``orderCreateTransaction``, ``orderFillTransaction``, etc.).
        """
        path = f"/accounts/{self._account_id}/orders"
        body = {
            "order": {
                "type": "MARKET",
                "instrument": pair,
                "units": str(units),
                "timeInForce": "FOK",
                "positionFill": "DEFAULT",
                "stopLossOnFill": {
                    "price": stop_loss,
                    "timeInForce": "GTC",
                },
                "takeProfitOnFill": {
                    "price": take_profit,
                    "timeInForce": "GTC",
                },
            }
        }

        data = self._request("POST", path, json_body=body)
        logger.info(
            "oanda_order_placed",
            pair=pair,
            units=units,
            stop_loss=stop_loss,
            take_profit=take_profit,
            order_id=data.get("orderCreateTransaction", {}).get("id"),
        )
        return data

    def get_open_trades(self, pair: str | None = None) -> list[dict]:
        """Return open trades, optionally filtered by instrument.

        Parameters
        ----------
        pair:
            If provided, only trades for this instrument are returned.

        Returns
        -------
        list[dict]
            Each dict represents an open trade with fields such as
            ``id``, ``instrument``, ``currentUnits``, ``price``, etc.
        """
        path = f"/accounts/{self._account_id}/trades"
        params: dict[str, Any] = {"state": "OPEN"}
        if pair is not None:
            params["instrument"] = pair

        data = self._request("GET", path, params=params)
        trades: list[dict] = data.get("trades", [])

        logger.info(
            "oanda_open_trades",
            pair=pair,
            count=len(trades),
        )
        return trades

    def close_trade(
        self,
        trade_id: str,
        units: int | None = None,
    ) -> dict:
        """Close (or partially close) a trade.

        Parameters
        ----------
        trade_id:
            The OANDA trade identifier.
        units:
            If provided, only this many units are closed (partial close).
            Must be a positive integer.  If ``None`` the entire trade is
            closed.

        Returns
        -------
        dict
            The OANDA response for the trade-close request.
        """
        path = f"/accounts/{self._account_id}/trades/{trade_id}/close"
        body: dict[str, Any] = {}
        if units is not None:
            body["units"] = str(units)

        data = self._request("PUT", path, json_body=body)
        logger.info(
            "oanda_trade_closed",
            trade_id=trade_id,
            units=units,
        )
        return data
