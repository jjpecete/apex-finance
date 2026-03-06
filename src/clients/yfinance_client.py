"""Yahoo Finance market data client — replaces OANDA for candles.

Provides EUR/USD (and other FX pair) candle data via yfinance, plus
cross-asset quotes for DXY, VIX, US10Y, Gold, SP500, and STOXX600.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import structlog
import yfinance as yf

logger = structlog.get_logger(__name__)

# Mapping from OANDA-style pair names to Yahoo Finance tickers.
_PAIR_TICKER_MAP: dict[str, str] = {
    "EUR_USD": "EURUSD=X",
    "GBP_USD": "GBPUSD=X",
    "USD_JPY": "USDJPY=X",
    "AUD_USD": "AUDUSD=X",
    "USD_CHF": "USDCHF=X",
    "USD_CAD": "USDCAD=X",
    "NZD_USD": "NZDUSD=X",
}

# yfinance interval codes and how many days of history each can fetch.
_INTERVAL_MAP: dict[str, tuple[str, str]] = {
    "1h": ("1h", "60d"),
    "1d": ("1d", "2y"),
}

# Cross-asset tickers
_CROSS_ASSET_TICKERS: dict[str, str] = {
    "DXY": "DX-Y.NYB",
    "VIX": "^VIX",
    "US10Y": "^TNX",
    "Gold": "GC=F",
    "SP500": "^GSPC",
    "STOXX600": "^STOXX",
}


class YFinanceClient:
    """Market data client backed by Yahoo Finance."""

    def fetch_candles(
        self,
        pair: str = "EUR_USD",
        interval: str = "1h",
        count: int = 500,
        start: str | None = None,
        end: str | None = None,
    ) -> pd.DataFrame:
        """Fetch OHLCV candles for a currency pair.

        Parameters
        ----------
        pair:
            OANDA-style pair name (e.g. ``"EUR_USD"``).
        interval:
            Candle interval: ``"1h"`` or ``"1d"``.
        count:
            Maximum number of bars to return.
        start:
            Optional start date (``"YYYY-MM-DD"``). When provided, fetches
            from this date instead of using a rolling period.
        end:
            Optional end date (``"YYYY-MM-DD"``).

        Returns
        -------
        pd.DataFrame
            Columns: ``[timestamp, open, high, low, close, volume]``.
        """
        ticker = _PAIR_TICKER_MAP.get(pair, f"{pair.replace('_', '')}=X")

        yf_interval, period = _INTERVAL_MAP.get(interval, ("1d", "2y"))

        logger.info(
            "yfinance_fetch_start",
            pair=pair,
            ticker=ticker,
            interval=yf_interval,
            period=period if start is None else f"{start}→{end or 'now'}",
        )

        download_kwargs: dict[str, Any] = {
            "interval": yf_interval,
            "progress": False,
            "auto_adjust": True,
        }
        if start is not None:
            download_kwargs["start"] = start
            if end is not None:
                download_kwargs["end"] = end
        else:
            download_kwargs["period"] = period

        df = yf.download(ticker, **download_kwargs)

        if df is None or df.empty:
            logger.warning("yfinance_empty_response", pair=pair, interval=interval)
            return pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])

        df = _flatten_columns(df)

        df = df.reset_index()
        # yfinance uses "Datetime" for intraday and "Date" for daily
        time_col = "Datetime" if "Datetime" in df.columns else "Date"
        df = df.rename(columns={time_col: "timestamp"})

        # Normalise column names to lowercase
        df.columns = [c.lower() for c in df.columns]

        # Ensure required columns exist
        for col in ("open", "high", "low", "close"):
            if col not in df.columns:
                logger.error("yfinance_missing_column", column=col)
                return pd.DataFrame(
                    columns=["timestamp", "open", "high", "low", "close", "volume"]
                )

        if "volume" not in df.columns:
            df["volume"] = 0

        df = df[["timestamp", "open", "high", "low", "close", "volume"]].copy()
        df = df.sort_values("timestamp").reset_index(drop=True)

        # Trim to requested count
        if len(df) > count:
            df = df.tail(count).reset_index(drop=True)

        logger.info(
            "yfinance_candles_fetched",
            pair=pair,
            interval=interval,
            bars=len(df),
        )
        return df

    @staticmethod
    def resample_to_h4(df_h1: pd.DataFrame) -> pd.DataFrame:
        """Resample H1 candles into 4-hour bars.

        Parameters
        ----------
        df_h1:
            DataFrame with columns ``[timestamp, open, high, low, close, volume]``.

        Returns
        -------
        pd.DataFrame
            4-hour OHLCV bars with the same column structure.
        """
        if df_h1.empty:
            return df_h1.copy()

        df = df_h1.copy()
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp")

        resampled = df.resample("4h").agg({
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        })

        resampled = resampled.dropna(subset=["open", "close"])
        resampled = resampled.reset_index()

        return resampled

    def fetch_cross_asset(self) -> dict[str, Any]:
        """Fetch latest cross-asset data (DXY, VIX, US10Y, Gold, SP500, STOXX600).

        Returns
        -------
        dict
            Keys: ``dxy``, ``vix``, ``us10y``, ``gold``,
            ``sp500_close``, ``stoxx600_close``,
            ``sp500_return_mtd``, ``stoxx600_return_mtd``.
        """
        result: dict[str, Any] = {}

        tickers_str = " ".join(_CROSS_ASSET_TICKERS.values())

        logger.info("yfinance_cross_asset_start", tickers=list(_CROSS_ASSET_TICKERS.keys()))

        df = yf.download(
            tickers_str,
            period="1mo",
            interval="1d",
            progress=False,
            auto_adjust=True,
        )

        if df is None or df.empty:
            logger.warning("yfinance_cross_asset_empty")
            return result

        df = _flatten_columns(df)

        for name, ticker in _CROSS_ASSET_TICKERS.items():
            try:
                close_col = _find_close_column(df, ticker)
                if close_col is None:
                    continue

                series = df[close_col].dropna()
                if series.empty:
                    continue

                latest = float(series.iloc[-1])
                key = name.lower()
                result[key] = latest

                # MTD returns for equity indices
                if name in ("SP500", "STOXX600") and len(series) >= 2:
                    first = float(series.iloc[0])
                    if first > 0:
                        mtd_return = (latest - first) / first
                        result[f"{key}_return_mtd"] = round(mtd_return, 6)
            except Exception:
                logger.exception("yfinance_cross_asset_parse_error", asset=name)

        logger.info(
            "yfinance_cross_asset_fetched",
            assets=list(result.keys()),
        )
        return result


def _flatten_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Flatten MultiIndex columns produced by yfinance >= 0.2.31.

    When downloading multiple tickers, yfinance returns a MultiIndex
    with levels ``(Price, Ticker)``.  For single tickers it may also
    return a MultiIndex with one level.  This helper flattens them to
    simple string column names.
    """
    if isinstance(df.columns, pd.MultiIndex):
        # For multi-ticker: "Close  ^GSPC" → "Close_^GSPC"
        # For single-ticker: ("Close", "EURUSD=X") → "Close"
        if df.columns.nlevels == 2:
            # Check if all second-level values are the same (single ticker)
            level1_vals = df.columns.get_level_values(1).unique()
            if len(level1_vals) == 1:
                df.columns = df.columns.get_level_values(0)
            else:
                df.columns = [
                    f"{price}_{ticker}" if ticker else price
                    for price, ticker in df.columns
                ]
        else:
            df.columns = ["_".join(str(c) for c in col).strip("_") for col in df.columns]
    return df


def _find_close_column(df: pd.DataFrame, ticker: str) -> str | None:
    """Find the Close column for a given ticker in a multi-ticker DataFrame."""
    # Try exact matches first
    candidates = [
        f"Close_{ticker}",
        f"close_{ticker}",
        "Close",
        "close",
    ]
    for col in candidates:
        if col in df.columns:
            return col

    # Fuzzy match
    for col in df.columns:
        col_lower = str(col).lower()
        if "close" in col_lower and ticker.lower() in col_lower:
            return str(col)

    return None
