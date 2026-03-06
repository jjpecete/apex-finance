"""CFTC Commitments of Traders (COT) report client (T110).

Fetches Legacy and Traders-in-Financial-Futures (TFF) reports from the CFTC
via the Socrata Open Data API (SODA).  Data is published weekly (Friday close
for Tuesday positions).

Reference: https://publicreporting.cftc.gov/
"""

from __future__ import annotations

from typing import Any

import requests
import structlog

logger = structlog.get_logger("apex.clients.cot")

_BASE_URL = "https://publicreporting.cftc.gov/resource/"

# Socrata dataset identifiers
_LEGACY_DATASET = "6dca-aqww"
_TFF_DATASET = "gpe5-46if"


class COTClient:
    """Client for CFTC COT reports via the Socrata Open Data API.

    Parameters
    ----------
    app_token:
        Optional Socrata application token.  Requests work without one but
        are subject to stricter throttling.
    timeout:
        HTTP request timeout in seconds.
    """

    def __init__(self, app_token: str = "", timeout: int = 30) -> None:
        self._app_token = app_token
        self._session = requests.Session()
        self._session.headers.update({"Accept": "application/json"})
        self._timeout = timeout

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fetch_legacy_report(
        self,
        instrument_code: str = "099741",
        limit: int = 52,
    ) -> list[dict[str, Any]]:
        """Fetch Legacy COT reports for a given CFTC contract market code.

        Parameters
        ----------
        instrument_code:
            CFTC contract market code.  Defaults to ``099741`` (Euro FX).
        limit:
            Maximum number of weekly reports to return (most recent first).

        Returns
        -------
        list[dict]
            Each dict contains ``report_date_as_yyyy_mm_dd``,
            ``noncomm_positions_long_all``, ``noncomm_positions_short_all``,
            ``noncomm_postions_spread_all``, ``comm_positions_long_all``,
            ``comm_positions_short_all``, and ``open_interest_all``.
        """
        params = self._base_params()
        params.update(
            {
                "cftc_contract_market_code": instrument_code,
                "$order": "report_date_as_yyyy_mm_dd DESC",
                "$limit": str(limit),
            }
        )

        raw = self._get(_LEGACY_DATASET, params, context="legacy")
        if raw is None:
            return []

        results: list[dict[str, Any]] = []
        for row in raw:
            results.append(
                {
                    "report_date": row.get("report_date_as_yyyy_mm_dd", ""),
                    "noncomm_long": _safe_int(row.get("noncomm_positions_long_all")),
                    "noncomm_short": _safe_int(row.get("noncomm_positions_short_all")),
                    "noncomm_spread": _safe_int(row.get("noncomm_postions_spread_all")),
                    "comm_long": _safe_int(row.get("comm_positions_long_all")),
                    "comm_short": _safe_int(row.get("comm_positions_short_all")),
                    "open_interest": _safe_int(row.get("open_interest_all")),
                }
            )

        logger.info(
            "cot_legacy_fetched",
            instrument_code=instrument_code,
            rows=len(results),
        )
        return results

    def fetch_tff_report(
        self,
        instrument_code: str = "099741",
        limit: int = 52,
    ) -> list[dict[str, Any]]:
        """Fetch Traders in Financial Futures (TFF) COT reports.

        Parameters
        ----------
        instrument_code:
            CFTC contract market code.  Defaults to ``099741`` (Euro FX).
        limit:
            Maximum number of weekly reports to return (most recent first).

        Returns
        -------
        list[dict]
            Each dict contains ``report_date``, ``lev_money_long``,
            ``lev_money_short``, ``asset_mgr_long``, ``asset_mgr_short``.
        """
        params = self._base_params()
        params.update(
            {
                "cftc_contract_market_code": instrument_code,
                "$order": "report_date_as_yyyy_mm_dd DESC",
                "$limit": str(limit),
            }
        )

        raw = self._get(_TFF_DATASET, params, context="tff")
        if raw is None:
            return []

        results: list[dict[str, Any]] = []
        for row in raw:
            results.append(
                {
                    "report_date": row.get("report_date_as_yyyy_mm_dd", ""),
                    "lev_money_long": _safe_int(row.get("lev_money_positions_long_all")),
                    "lev_money_short": _safe_int(row.get("lev_money_positions_short_all")),
                    "asset_mgr_long": _safe_int(row.get("asset_mgr_positions_long_all")),
                    "asset_mgr_short": _safe_int(row.get("asset_mgr_positions_short_all")),
                }
            )

        logger.info(
            "cot_tff_fetched",
            instrument_code=instrument_code,
            rows=len(results),
        )
        return results

    # ------------------------------------------------------------------
    # Calculations
    # ------------------------------------------------------------------

    @staticmethod
    def calculate_net_speculative(report: dict[str, Any]) -> int:
        """Return non-commercial net speculative position (long - short).

        Parameters
        ----------
        report:
            A single report dict as returned by :meth:`fetch_legacy_report`.
        """
        long_val = report.get("noncomm_long", 0) or 0
        short_val = report.get("noncomm_short", 0) or 0
        return long_val - short_val

    @staticmethod
    def calculate_pct_52w(net_spec: int, history: list[int]) -> float:
        """Calculate percentile rank of *net_spec* within trailing 52 weeks.

        Parameters
        ----------
        net_spec:
            Current net speculative position.
        history:
            List of historical net speculative values (most recent first).

        Returns
        -------
        float
            Percentile rank in ``[0.0, 100.0]``.  Returns ``50.0`` when
            *history* is empty to avoid division-by-zero.
        """
        if not history:
            return 50.0

        below = sum(1 for v in history if v <= net_spec)
        return round((below / len(history)) * 100.0, 2)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _base_params(self) -> dict[str, str]:
        """Return query parameters common to every Socrata request."""
        params: dict[str, str] = {}
        if self._app_token:
            params["$$app_token"] = self._app_token
        return params

    def _get(
        self,
        dataset: str,
        params: dict[str, str],
        context: str = "",
    ) -> list[dict[str, Any]] | None:
        """Execute a GET request against a Socrata dataset endpoint."""
        url = f"{_BASE_URL}{dataset}.json"

        log = logger.bind(dataset=dataset, context=context, url=url)
        log.debug("cot_request_start")

        try:
            resp = self._session.get(url, params=params, timeout=self._timeout)
            resp.raise_for_status()
        except requests.exceptions.Timeout:
            log.error("cot_request_timeout")
            return None
        except requests.exceptions.ConnectionError as exc:
            log.error("cot_connection_error", error=str(exc))
            return None
        except requests.exceptions.HTTPError as exc:
            log.error(
                "cot_http_error",
                status_code=resp.status_code,
                error=str(exc),
            )
            return None

        try:
            data = resp.json()
        except ValueError as exc:
            log.error("cot_parse_error", error=str(exc))
            return None

        if not isinstance(data, list):
            log.error("cot_unexpected_format", type=type(data).__name__)
            return None

        return data


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------


def _safe_int(value: Any) -> int | None:
    """Coerce a Socrata field value to ``int``, returning ``None`` on failure."""
    if value is None:
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None
