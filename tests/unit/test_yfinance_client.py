"""Unit tests for the YFinance market data client (mocked yf.download)."""

from __future__ import annotations

from unittest.mock import patch

import pandas as pd
import pytest

from src.clients.yfinance_client import YFinanceClient, _flatten_columns


@pytest.fixture
def client() -> YFinanceClient:
    return YFinanceClient()


def _make_h1_dataframe(n: int = 24) -> pd.DataFrame:
    """Create a synthetic H1 candle DataFrame."""
    base = 1.0750
    rows = []
    for i in range(n):
        rows.append({
            "timestamp": pd.Timestamp("2026-03-01") + pd.Timedelta(hours=i),
            "open": base + i * 0.0001,
            "high": base + i * 0.0001 + 0.0005,
            "low": base + i * 0.0001 - 0.0003,
            "close": base + (i + 1) * 0.0001,
            "volume": 1000 + i,
        })
    return pd.DataFrame(rows)


def _make_yf_download_result(n: int = 50, ticker: str = "EURUSD=X") -> pd.DataFrame:
    """Create a DataFrame that mimics yf.download output."""
    base = 1.0750
    dates = pd.date_range("2026-01-01", periods=n, freq="1h")
    data = {
        "Open": [base + i * 0.0001 for i in range(n)],
        "High": [base + i * 0.0001 + 0.0005 for i in range(n)],
        "Low": [base + i * 0.0001 - 0.0003 for i in range(n)],
        "Close": [base + (i + 1) * 0.0001 for i in range(n)],
        "Volume": [1000 + i for i in range(n)],
    }
    df = pd.DataFrame(data, index=dates)
    df.index.name = "Datetime"
    return df


def _make_yf_multiindex_result(ticker: str = "EURUSD=X") -> pd.DataFrame:
    """Create a DataFrame with MultiIndex columns (yfinance >= 0.2.31)."""
    n = 10
    base = 1.0750
    dates = pd.date_range("2026-01-01", periods=n, freq="1h")
    data = {
        ("Close", ticker): [base + (i + 1) * 0.0001 for i in range(n)],
        ("High", ticker): [base + i * 0.0001 + 0.0005 for i in range(n)],
        ("Low", ticker): [base + i * 0.0001 - 0.0003 for i in range(n)],
        ("Open", ticker): [base + i * 0.0001 for i in range(n)],
        ("Volume", ticker): [1000 + i for i in range(n)],
    }
    df = pd.DataFrame(data, index=dates)
    df.index.name = "Datetime"
    df.columns = pd.MultiIndex.from_tuples(df.columns, names=["Price", "Ticker"])
    return df


class TestFetchCandles:
    """Tests for YFinanceClient.fetch_candles."""

    @patch("src.clients.yfinance_client.yf.download")
    def test_basic_fetch(self, mock_download: object, client: YFinanceClient) -> None:
        mock_download.return_value = _make_yf_download_result(50)  # type: ignore[union-attr]
        df = client.fetch_candles("EUR_USD", "1h", count=500)

        assert not df.empty
        assert list(df.columns) == ["timestamp", "open", "high", "low", "close", "volume"]
        assert len(df) == 50

    @patch("src.clients.yfinance_client.yf.download")
    def test_count_limit(self, mock_download: object, client: YFinanceClient) -> None:
        mock_download.return_value = _make_yf_download_result(100)  # type: ignore[union-attr]
        df = client.fetch_candles("EUR_USD", "1h", count=30)

        assert len(df) == 30

    @patch("src.clients.yfinance_client.yf.download")
    def test_empty_response(self, mock_download: object, client: YFinanceClient) -> None:
        mock_download.return_value = pd.DataFrame()  # type: ignore[union-attr]
        df = client.fetch_candles("EUR_USD", "1h")

        assert df.empty
        assert list(df.columns) == ["timestamp", "open", "high", "low", "close", "volume"]

    @patch("src.clients.yfinance_client.yf.download")
    def test_multiindex_columns(self, mock_download: object, client: YFinanceClient) -> None:
        mock_download.return_value = _make_yf_multiindex_result()  # type: ignore[union-attr]
        df = client.fetch_candles("EUR_USD", "1h")

        assert not df.empty
        assert "close" in df.columns
        assert "open" in df.columns

    @patch("src.clients.yfinance_client.yf.download")
    def test_daily_interval(self, mock_download: object, client: YFinanceClient) -> None:
        n = 30
        base = 1.0750
        dates = pd.date_range("2026-01-01", periods=n, freq="1D")
        data = {
            "Open": [base] * n,
            "High": [base + 0.001] * n,
            "Low": [base - 0.001] * n,
            "Close": [base + 0.0005] * n,
            "Volume": [5000] * n,
        }
        df_mock = pd.DataFrame(data, index=dates)
        df_mock.index.name = "Date"
        mock_download.return_value = df_mock  # type: ignore[union-attr]

        df = client.fetch_candles("EUR_USD", "1d", count=30)
        assert not df.empty
        assert len(df) == 30

    @patch("src.clients.yfinance_client.yf.download")
    def test_unknown_pair_mapping(self, mock_download: object, client: YFinanceClient) -> None:
        mock_download.return_value = _make_yf_download_result(10)  # type: ignore[union-attr]
        client.fetch_candles("CHF_JPY", "1h")

        # Should construct ticker as CHFJPY=X
        call_args = mock_download.call_args  # type: ignore[union-attr]
        assert call_args[0][0] == "CHFJPY=X"


class TestResampleToH4:
    """Tests for YFinanceClient.resample_to_h4."""

    def test_basic_resample(self) -> None:
        df_h1 = _make_h1_dataframe(24)
        df_h4 = YFinanceClient.resample_to_h4(df_h1)

        assert not df_h4.empty
        # 24 hours → 6 four-hour bars
        assert len(df_h4) == 6
        assert list(df_h4.columns) == ["timestamp", "open", "high", "low", "close", "volume"]

    def test_empty_input(self) -> None:
        df_empty = pd.DataFrame(columns=["timestamp", "open", "high", "low", "close", "volume"])
        df_h4 = YFinanceClient.resample_to_h4(df_empty)
        assert df_h4.empty

    def test_ohlc_aggregation(self) -> None:
        df_h1 = _make_h1_dataframe(4)
        df_h4 = YFinanceClient.resample_to_h4(df_h1)

        assert len(df_h4) == 1
        row = df_h4.iloc[0]
        # First bar's open should be first H1 open
        assert row["open"] == df_h1.iloc[0]["open"]
        # High should be max of all H1 highs
        assert row["high"] == df_h1["high"].max()
        # Low should be min of all H1 lows
        assert row["low"] == df_h1["low"].min()
        # Close should be last H1 close
        assert row["close"] == df_h1.iloc[-1]["close"]
        # Volume should be sum
        assert row["volume"] == df_h1["volume"].sum()


class TestFetchCrossAsset:
    """Tests for YFinanceClient.fetch_cross_asset."""

    @patch("src.clients.yfinance_client.yf.download")
    def test_basic_cross_asset(self, mock_download: object, client: YFinanceClient) -> None:
        # Build a multi-ticker result
        n = 22
        dates = pd.date_range("2026-02-01", periods=n, freq="1D")
        tickers = list({"DX-Y.NYB", "^VIX", "^TNX", "GC=F", "^GSPC", "^STOXX"})

        data = {}
        for ticker in tickers:
            base = {"DX-Y.NYB": 104.0, "^VIX": 18.0, "^TNX": 4.3, "GC=F": 2050.0,
                     "^GSPC": 5200.0, "^STOXX": 510.0}.get(ticker, 100.0)
            data[("Close", ticker)] = [base + i * 0.1 for i in range(n)]
            data[("Open", ticker)] = [base] * n
            data[("High", ticker)] = [base + i * 0.1 + 1.0 for i in range(n)]
            data[("Low", ticker)] = [base + i * 0.1 - 0.5 for i in range(n)]
            data[("Volume", ticker)] = [100000] * n

        df = pd.DataFrame(data, index=dates)
        df.columns = pd.MultiIndex.from_tuples(df.columns, names=["Price", "Ticker"])
        mock_download.return_value = df  # type: ignore[union-attr]

        result = client.fetch_cross_asset()

        assert isinstance(result, dict)
        # Should have close values for assets
        assert len(result) > 0

    @patch("src.clients.yfinance_client.yf.download")
    def test_empty_cross_asset(self, mock_download: object, client: YFinanceClient) -> None:
        mock_download.return_value = pd.DataFrame()  # type: ignore[union-attr]
        result = client.fetch_cross_asset()
        assert result == {}


class TestFlattenColumns:
    """Tests for the _flatten_columns helper."""

    def test_regular_columns_unchanged(self) -> None:
        df = pd.DataFrame({"Close": [1], "Open": [2]})
        result = _flatten_columns(df)
        assert list(result.columns) == ["Close", "Open"]

    def test_single_ticker_multiindex(self) -> None:
        df = pd.DataFrame({
            ("Close", "EURUSD=X"): [1.08],
            ("Open", "EURUSD=X"): [1.07],
        })
        df.columns = pd.MultiIndex.from_tuples(df.columns)
        result = _flatten_columns(df)
        assert "Close" in result.columns
        assert "Open" in result.columns

    def test_multi_ticker_multiindex(self) -> None:
        df = pd.DataFrame({
            ("Close", "^GSPC"): [5200.0],
            ("Close", "^VIX"): [18.0],
        })
        df.columns = pd.MultiIndex.from_tuples(df.columns)
        result = _flatten_columns(df)
        assert "Close_^GSPC" in result.columns
        assert "Close_^VIX" in result.columns
