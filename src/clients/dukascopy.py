"""Dukascopy historical tick data downloader and aggregator."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd
import structlog

if TYPE_CHECKING:
    from datetime import date

logger = structlog.get_logger(__name__)


class DukascopyClient:
    """Download and aggregate Dukascopy tick data to OHLCV candles.

    Downloads .bi5 files (LZMA compressed), decompresses to ticks,
    aggregates to H1/H4/D candles using bid midpoint.
    """

    def __init__(self, cache_dir: str = "data/dukascopy"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def download_range(self, pair: str, start: date, end: date) -> pd.DataFrame:
        """Download tick data for date range and aggregate to candles.

        This is a one-time process for backtesting setup.
        Live trading uses OANDA API instead.
        """
        logger.info("dukascopy_download_start", pair=pair,
                    start=str(start), end=str(end))
        # NOTE: Implementation would download .bi5 files from Dukascopy
        # For now, returns empty DataFrame with correct columns
        return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])

    def aggregate_ticks(self, ticks: pd.DataFrame, timeframe: str) -> pd.DataFrame:
        """Aggregate tick data to OHLCV candles.

        Args:
            ticks: DataFrame with columns [timestamp, ask, bid, ask_volume, bid_volume]
            timeframe: 'H1', 'H4', or 'D'

        Returns: DataFrame with [timestamp, open, high, low, close, volume]
        """
        if ticks.empty:
            return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])

        # Calculate mid price
        ticks = ticks.copy()
        ticks["mid"] = (ticks["ask"] + ticks["bid"]) / 2
        ticks = ticks.set_index("timestamp")

        # Resample based on timeframe
        freq_map = {"H1": "1h", "H4": "4h", "D": "1D"}
        freq = freq_map.get(timeframe, "4h")

        ohlcv = ticks["mid"].resample(freq).agg(
            open="first", high="max", low="min", close="last"
        )

        if "ask_volume" in ticks.columns:
            ohlcv["volume"] = ticks["ask_volume"].resample(freq).sum()
        else:
            ohlcv["volume"] = 0

        ohlcv = ohlcv.dropna(subset=["open"])
        return ohlcv.reset_index()

    def validate_gaps(self, df: pd.DataFrame, max_gap_hours: int = 4) -> list[dict]:
        """Check for gaps > max_gap_hours (excluding weekends).

        Returns list of gap descriptions for manual review.
        """
        gaps = []
        if len(df) < 2:
            return gaps

        timestamps = pd.to_datetime(df["timestamp"]).sort_values()
        for i in range(1, len(timestamps)):
            diff = timestamps.iloc[i] - timestamps.iloc[i - 1]
            hours = diff.total_seconds() / 3600

            # Skip weekends (Friday 22:00 to Sunday 22:00 = ~48h)
            prev_day = timestamps.iloc[i - 1].weekday()
            if prev_day == 4 and hours < 52:  # Friday gap
                continue

            if hours > max_gap_hours:
                gaps.append({
                    "start": str(timestamps.iloc[i - 1]),
                    "end": str(timestamps.iloc[i]),
                    "gap_hours": round(hours, 1),
                })

        if gaps:
            logger.warning("data_gaps_found", count=len(gaps))

        return gaps
