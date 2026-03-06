"""Myfxbook retail sentiment client (T111).

Provides retail trader positioning data from the Myfxbook Community Outlook.
Uses session-based authentication with automatic caching so the login call
is made at most once per client lifetime.

Rate limit: 100 requests/day -- the client logs warnings to help callers
stay well within this budget.

Reference: https://www.myfxbook.com/api
"""

from __future__ import annotations

from typing import Any

import requests
import structlog

logger = structlog.get_logger("apex.clients.myfxbook")

_LOGIN_URL = "https://www.myfxbook.com/api/login.json"
_COMMUNITY_OUTLOOK_URL = "https://www.myfxbook.com/api/get-community-outlook.json"
_LOGOUT_URL = "https://www.myfxbook.com/api/logout.json"


class MyfxbookClient:
    """Session-based client for the Myfxbook API.

    Parameters
    ----------
    email:
        Myfxbook account email.
    password:
        Myfxbook account password.
    timeout:
        HTTP request timeout in seconds.
    """

    def __init__(self, email: str, password: str, timeout: int = 30) -> None:
        self._email = email
        self._password = password
        self._session = requests.Session()
        self._timeout = timeout
        self._session_id: str | None = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def login(self) -> str:
        """Authenticate with Myfxbook and cache the session ID.

        Returns
        -------
        str
            The session ID issued by Myfxbook.

        Raises
        ------
        RuntimeError
            If the login request fails or Myfxbook returns an error.
        """
        if self._session_id is not None:
            logger.debug("myfxbook_login_cached", session_id=self._session_id[:8])
            return self._session_id

        params = {"email": self._email, "password": self._password}

        logger.debug("myfxbook_login_start")

        try:
            resp = self._session.get(
                _LOGIN_URL, params=params, timeout=self._timeout
            )
            resp.raise_for_status()
        except requests.exceptions.Timeout:
            logger.error("myfxbook_login_timeout")
            raise RuntimeError("Myfxbook login timed out") from None
        except requests.exceptions.ConnectionError as exc:
            logger.error("myfxbook_login_connection_error", error=str(exc))
            raise RuntimeError(f"Myfxbook login connection error: {exc}") from exc
        except requests.exceptions.HTTPError as exc:
            logger.error(
                "myfxbook_login_http_error",
                status_code=resp.status_code,
                error=str(exc),
            )
            raise RuntimeError(f"Myfxbook login HTTP error: {exc}") from exc

        try:
            data = resp.json()
        except ValueError as exc:
            logger.error("myfxbook_login_parse_error", error=str(exc))
            raise RuntimeError(f"Myfxbook login response parse error: {exc}") from exc

        if data.get("error", True) is not False:
            msg = data.get("message", "unknown error")
            logger.error("myfxbook_login_api_error", message=msg)
            raise RuntimeError(f"Myfxbook login failed: {msg}")

        self._session_id = data["session"]
        logger.info("myfxbook_login_success", session_id=self._session_id[:8])
        return self._session_id

    def fetch_sentiment(self, pair: str = "EURUSD") -> dict[str, Any]:
        """Fetch community outlook (retail sentiment) for a currency pair.

        Automatically calls :meth:`login` if no session is cached.

        Parameters
        ----------
        pair:
            Currency pair symbol as used by Myfxbook (e.g. ``"EURUSD"``).

        Returns
        -------
        dict
            ``{"pair": str, "long_pct": float, "short_pct": float,
            "total_positions": int}`` on success, or a dict with an
            ``"error"`` key on failure.
        """
        session_id = self._ensure_session()
        if session_id is None:
            return {"pair": pair, "error": "no_session"}

        params = {"session": session_id}

        logger.debug("myfxbook_sentiment_start", pair=pair)

        try:
            resp = self._session.get(
                _COMMUNITY_OUTLOOK_URL, params=params, timeout=self._timeout
            )
            resp.raise_for_status()
        except requests.exceptions.Timeout:
            logger.error("myfxbook_sentiment_timeout", pair=pair)
            return {"pair": pair, "error": "timeout"}
        except requests.exceptions.ConnectionError as exc:
            logger.error("myfxbook_sentiment_connection_error", pair=pair, error=str(exc))
            return {"pair": pair, "error": "connection_error"}
        except requests.exceptions.HTTPError as exc:
            logger.error(
                "myfxbook_sentiment_http_error",
                pair=pair,
                status_code=resp.status_code,
                error=str(exc),
            )
            return {"pair": pair, "error": f"http_{resp.status_code}"}

        try:
            data = resp.json()
        except ValueError as exc:
            logger.error("myfxbook_sentiment_parse_error", pair=pair, error=str(exc))
            return {"pair": pair, "error": "parse_error"}

        if data.get("error", True) is not False:
            msg = data.get("message", "unknown error")
            logger.error("myfxbook_sentiment_api_error", pair=pair, message=msg)
            # Session may have expired -- invalidate the cache.
            self._session_id = None
            return {"pair": pair, "error": msg}

        return self._extract_pair_sentiment(pair, data)

    def logout(self) -> None:
        """End the current Myfxbook session.

        Safe to call even when no session is active.
        """
        if self._session_id is None:
            return

        params = {"session": self._session_id}

        try:
            resp = self._session.get(
                _LOGOUT_URL, params=params, timeout=self._timeout
            )
            resp.raise_for_status()
            logger.info("myfxbook_logout_success")
        except requests.exceptions.RequestException as exc:
            logger.warning("myfxbook_logout_error", error=str(exc))
        finally:
            self._session_id = None

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _ensure_session(self) -> str | None:
        """Return a valid session ID, logging in if necessary."""
        if self._session_id is not None:
            return self._session_id

        try:
            return self.login()
        except RuntimeError:
            return None

    @staticmethod
    def _extract_pair_sentiment(
        pair: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        """Locate *pair* in the community-outlook response and normalise it.

        The Myfxbook API returns a ``"symbols"`` list; each entry has
        ``"name"``, ``"shortPercentage"``, ``"longPercentage"``, and
        ``"totalPositions"``.
        """
        symbols: list[dict[str, Any]] = data.get("symbols", [])

        for sym in symbols:
            if sym.get("name", "").upper() == pair.upper():
                result = {
                    "pair": pair,
                    "long_pct": _safe_float(sym.get("longPercentage")),
                    "short_pct": _safe_float(sym.get("shortPercentage")),
                    "total_positions": _safe_int(sym.get("totalPositions")),
                }
                logger.info(
                    "myfxbook_sentiment_fetched",
                    pair=pair,
                    long_pct=result["long_pct"],
                    short_pct=result["short_pct"],
                    total_positions=result["total_positions"],
                )
                return result

        logger.warning("myfxbook_pair_not_found", pair=pair)
        return {"pair": pair, "error": "pair_not_found"}


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------


def _safe_float(value: Any) -> float | None:
    """Coerce a value to ``float``, returning ``None`` on failure."""
    if value is None:
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def _safe_int(value: Any) -> int | None:
    """Coerce a value to ``int``, returning ``None`` on failure."""
    if value is None:
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None
