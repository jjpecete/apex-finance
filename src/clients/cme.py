"""CME/Nasdaq Data Link client for EUR/USD options implied volatility."""
from __future__ import annotations

import requests
import structlog

logger = structlog.get_logger(__name__)

class CMEClient:
    """Fetch EUR/USD options implied volatility from Nasdaq Data Link."""

    BASE_URL = "https://data.nasdaq.com/api/v3/datasets"

    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        self.session = requests.Session()

    def fetch_eurusd_options(self, start_date: str | None = None,
                            end_date: str | None = None,
                            limit: int = 252) -> list[dict]:
        """Fetch EUR/USD futures/options data.

        Dataset: CME/EC1 (front month EUR/USD futures)
        """
        params: dict = {"api_key": self.api_key, "limit": limit}
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date

        try:
            resp = self.session.get(
                f"{self.BASE_URL}/CME/EC1.json",
                params=params,
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()

            dataset = data.get("dataset", {})
            columns = dataset.get("column_names", [])
            rows = dataset.get("data", [])

            results = []
            for row in rows:
                record = dict(zip(columns, row, strict=False))
                results.append(record)

            logger.info("cme_data_fetched", records=len(results))
            return results

        except Exception as e:
            logger.error("cme_fetch_error", error=str(e))
            return []
