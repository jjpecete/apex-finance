"""ECB Statistical Data Warehouse (SDW) API client (T109).

Fetches key euro-area macro indicators from the ECB's SDMX-JSON REST API.
No authentication is required.  Rate limiting is enforced at 1 request/second.

Reference: https://data.ecb.europa.eu/help/api/data
"""

from __future__ import annotations

import time
from typing import Any

import requests
import structlog

logger = structlog.get_logger("apex.clients.ecb")

_BASE_URL = "https://data-api.ecb.europa.eu/service/data/"


class ECBClient:
    """Client for the ECB Statistical Data Warehouse REST API.

    All responses are requested as JSON (``?format=jsondata``) and parsed from
    the ECB's SDMX-JSON structure into simple ``{date: value}`` dicts.
    """

    def __init__(self, timeout: int = 30) -> None:
        self._session = requests.Session()
        self._session.headers.update({"Accept": "application/json"})
        self._timeout = timeout
        self._last_request_ts: float = 0.0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fetch_deposit_rate(self) -> dict[str, Any]:
        """ECB deposit facility rate (DFR).

        Series: FM.B.U2.EUR.4F.KR.DFR.LEV
        """
        return self._fetch_series("FM", "B.U2.EUR.4F.KR.DFR.LEV")

    def fetch_main_refinancing_rate(self) -> dict[str, Any]:
        """ECB main refinancing operations rate (MRR).

        Series: FM.B.U2.EUR.4F.KR.MRR_FR.LEV
        """
        return self._fetch_series("FM", "B.U2.EUR.4F.KR.MRR_FR.LEV")

    def fetch_hicp(self, country: str = "U2") -> dict[str, Any]:
        """Harmonised Index of Consumer Prices (annual rate of change).

        Series: ICP.M.{country}.N.000000.4.ANR
        """
        key = f"M.{country}.N.000000.4.ANR"
        return self._fetch_series("ICP", key)

    def fetch_yields(self, maturity: str = "10Y") -> dict[str, Any]:
        """Euro-area government bond yields.

        Uses the Yield Curve (YC) dataflow.  *maturity* is passed as-is into
        the series key (e.g. ``10Y``).

        Series pattern: YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_{maturity}
        """
        key = f"B.U2.EUR.4F.G_N_A.SV_C_YM.SR_{maturity}"
        return self._fetch_series("YC", key)

    def fetch_unemployment(self) -> dict[str, Any]:
        """Euro-area unemployment rate (seasonally adjusted).

        Series: STS.M.I9.S.UNEH.RTT000.4.000
        """
        return self._fetch_series("STS", "M.I9.S.UNEH.RTT000.4.000")

    def fetch_gdp(self) -> dict[str, Any]:
        """Euro-area real GDP growth (quarter-on-quarter, seasonally adjusted).

        Series: MNA.Q.Y.I9.W2.S1.S1.B.B1GQ._Z._Z._Z.EUR.V.N
        """
        return self._fetch_series(
            "MNA", "Q.Y.I9.W2.S1.S1.B.B1GQ._Z._Z._Z.EUR.V.N"
        )

    def fetch_eurusd_ref_rate(self) -> dict[str, Any]:
        """EUR/USD reference exchange rate.

        Series: EXR.D.USD.EUR.SP00.A
        """
        return self._fetch_series("EXR", "D.USD.EUR.SP00.A")

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _throttle(self) -> None:
        """Enforce a minimum 1-second gap between consecutive requests."""
        elapsed = time.monotonic() - self._last_request_ts
        if elapsed < 1.0:
            time.sleep(1.0 - elapsed)

    def _fetch_series(self, dataflow: str, key: str) -> dict[str, Any]:
        """Fetch a single data series and return ``{dates: [...], values: [...], metadata: {...}}``."""
        url = f"{_BASE_URL}{dataflow}/{key}"
        params = {"format": "jsondata"}

        self._throttle()

        log = logger.bind(dataflow=dataflow, key=key, url=url)
        log.debug("ecb_request_start")

        try:
            resp = self._session.get(url, params=params, timeout=self._timeout)
            self._last_request_ts = time.monotonic()
            resp.raise_for_status()
        except requests.exceptions.Timeout:
            log.error("ecb_request_timeout")
            return {"dates": [], "values": [], "metadata": {}, "error": "timeout"}
        except requests.exceptions.ConnectionError as exc:
            log.error("ecb_connection_error", error=str(exc))
            return {"dates": [], "values": [], "metadata": {}, "error": "connection_error"}
        except requests.exceptions.HTTPError as exc:
            log.error(
                "ecb_http_error",
                status_code=resp.status_code,
                error=str(exc),
            )
            return {
                "dates": [],
                "values": [],
                "metadata": {},
                "error": f"http_{resp.status_code}",
            }

        try:
            data = resp.json()
            return self._parse_sdmx_json(data)
        except (ValueError, KeyError, IndexError) as exc:
            log.error("ecb_parse_error", error=str(exc))
            return {"dates": [], "values": [], "metadata": {}, "error": "parse_error"}

    @staticmethod
    def _parse_sdmx_json(payload: dict[str, Any]) -> dict[str, Any]:
        """Extract dates and observation values from ECB SDMX-JSON format.

        The ECB SDMX-JSON structure nests observations under::

            dataSets[0].series["0:0:..."].observations

        and period labels under::

            structure.dimensions.observation[0].values

        Returns
        -------
        dict
            ``{"dates": [str, ...], "values": [float|None, ...], "metadata": {...}}``
        """
        dataset = payload["dataSets"][0]
        # There is usually exactly one series in the response.
        series_key = next(iter(dataset["series"]))
        observations = dataset["series"][series_key]["observations"]

        # Observation dimension (time periods)
        obs_dims = payload["structure"]["dimensions"]["observation"]
        time_dim = next(d for d in obs_dims if d["id"] == "TIME_PERIOD")
        period_values = time_dim["values"]

        dates: list[str] = []
        values: list[float | None] = []

        for idx_str in sorted(observations.keys(), key=int):
            idx = int(idx_str)
            dates.append(period_values[idx]["id"])
            obs_array = observations[idx_str]
            values.append(obs_array[0] if obs_array else None)

        # Collect basic metadata from the series-level dimensions
        metadata: dict[str, str] = {}
        series_dims = payload["structure"]["dimensions"]["series"]
        key_parts = series_key.split(":")
        for i, dim in enumerate(series_dims):
            if i < len(key_parts):
                val_idx = int(key_parts[i])
                if val_idx < len(dim["values"]):
                    metadata[dim["id"]] = dim["values"][val_idx]["name"]

        logger.info(
            "ecb_series_fetched",
            observations=len(dates),
            first_date=dates[0] if dates else None,
            last_date=dates[-1] if dates else None,
        )

        return {"dates": dates, "values": values, "metadata": metadata}
