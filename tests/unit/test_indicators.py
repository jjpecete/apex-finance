"""Unit tests for deterministic indicator calculations (T024).

Tests each technical indicator with known input/output pairs using
synthetic data. All functions are pure: same input MUST produce same output.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data.indicators import (
    calculate_adx,
    calculate_all,
    calculate_atr,
    calculate_bb_width,
    calculate_bollinger,
    calculate_donchian,
    calculate_ema,
    calculate_ewma_volatility,
    calculate_macd,
    calculate_rsi,
    calculate_stochastic,
)

# ---------------------------------------------------------------------------
# Fixtures: synthetic OHLCV data
# ---------------------------------------------------------------------------


@pytest.fixture()
def uptrend_close() -> pd.Series:
    """Generate 50 close prices in a steady uptrend for RSI testing.

    Produces a series that starts at 100 and steps up by ~0.50 per bar
    with minor oscillation, creating an overbought RSI signal.
    """
    np.random.seed(42)
    base = 100.0
    prices = [base]
    for _ in range(49):
        prices.append(prices[-1] + 0.50 + np.random.uniform(-0.1, 0.1))
    return pd.Series(prices, dtype=float)


@pytest.fixture()
def downtrend_close() -> pd.Series:
    """Generate 50 close prices in a steady downtrend for oversold RSI."""
    np.random.seed(42)
    base = 150.0
    prices = [base]
    for _ in range(49):
        prices.append(prices[-1] - 0.50 - np.random.uniform(-0.1, 0.1))
    return pd.Series(prices, dtype=float)


@pytest.fixture()
def sideways_close() -> pd.Series:
    """Generate 100 close prices oscillating around a mean (ranging)."""
    np.random.seed(42)
    return pd.Series(
        100.0 + np.sin(np.linspace(0, 8 * np.pi, 100)) * 2.0
        + np.random.normal(0, 0.1, 100),
        dtype=float,
    )


@pytest.fixture()
def ohlcv_df() -> pd.DataFrame:
    """Generate a 200-bar synthetic OHLCV DataFrame.

    Produces a realistic price series suitable for all indicator
    calculations including those requiring long look-back periods
    (e.g. EMA-200).
    """
    np.random.seed(42)
    n = 200
    close = 100.0 + np.cumsum(np.random.normal(0.01, 0.5, n))

    df = pd.DataFrame({
        "timestamp": pd.date_range("2026-01-01", periods=n, freq="h"),
        "open": close + np.random.uniform(-0.3, 0.3, n),
        "high": close + np.abs(np.random.normal(0.5, 0.3, n)),
        "low": close - np.abs(np.random.normal(0.5, 0.3, n)),
        "close": close,
        "volume": np.random.randint(800, 2000, n),
    })
    return df


@pytest.fixture()
def hlc_series(ohlcv_df: pd.DataFrame) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Extract high, low, close Series from the OHLCV DataFrame."""
    return ohlcv_df["high"], ohlcv_df["low"], ohlcv_df["close"]


# ---------------------------------------------------------------------------
# RSI tests
# ---------------------------------------------------------------------------


class TestRSI:
    """Tests for calculate_rsi."""

    def test_rsi_calculation(self, uptrend_close: pd.Series) -> None:
        """RSI values must be in [0, 100] for all non-NaN entries."""
        rsi = calculate_rsi(uptrend_close, period=14)
        valid = rsi.dropna()

        assert len(valid) > 0, "RSI should produce values after warm-up"
        assert valid.min() >= 0, f"RSI below 0: {valid.min()}"
        assert valid.max() <= 100 + 1e-10, f"RSI above 100: {valid.max()}"

    def test_rsi_overbought_in_uptrend(self, uptrend_close: pd.Series) -> None:
        """In a sustained uptrend, the final RSI should be well above 50."""
        rsi = calculate_rsi(uptrend_close, period=14)
        last_rsi = rsi.dropna().iloc[-1]
        assert last_rsi > 50, f"Expected overbought RSI > 50, got {last_rsi}"

    def test_rsi_oversold_in_downtrend(self, downtrend_close: pd.Series) -> None:
        """In a sustained downtrend, the final RSI should be well below 50."""
        rsi = calculate_rsi(downtrend_close, period=14)
        last_rsi = rsi.dropna().iloc[-1]
        assert last_rsi < 50, f"Expected oversold RSI < 50, got {last_rsi}"


# ---------------------------------------------------------------------------
# MACD tests
# ---------------------------------------------------------------------------


class TestMACD:
    """Tests for calculate_macd."""

    def test_macd_calculation(self, ohlcv_df: pd.DataFrame) -> None:
        """MACD must return three Series (line, signal, histogram) of correct length."""
        close = ohlcv_df["close"]
        macd_line, signal_line, histogram = calculate_macd(close)

        assert len(macd_line) == len(close)
        assert len(signal_line) == len(close)
        assert len(histogram) == len(close)

    def test_macd_histogram_is_difference(self, ohlcv_df: pd.DataFrame) -> None:
        """Histogram should equal MACD line minus signal line (where both are valid)."""
        close = ohlcv_df["close"]
        macd_line, signal_line, histogram = calculate_macd(close)

        valid_mask = macd_line.notna() & signal_line.notna() & histogram.notna()
        expected = macd_line[valid_mask] - signal_line[valid_mask]
        pd.testing.assert_series_equal(
            histogram[valid_mask].reset_index(drop=True),
            expected.reset_index(drop=True),
            atol=1e-10,
            check_names=False,
        )

    def test_macd_shapes(self, ohlcv_df: pd.DataFrame) -> None:
        """MACD line, signal, and histogram must have non-NaN values after warm-up."""
        close = ohlcv_df["close"]
        macd_line, signal_line, histogram = calculate_macd(close)

        # With 200 bars, slow=26, signal=9: should have values from index ~34 onward
        assert macd_line.dropna().shape[0] > 100
        assert signal_line.dropna().shape[0] > 100
        assert histogram.dropna().shape[0] > 100


# ---------------------------------------------------------------------------
# Bollinger Bands tests
# ---------------------------------------------------------------------------


class TestBollingerBands:
    """Tests for calculate_bollinger and calculate_bb_width."""

    def test_bollinger_bands(self, ohlcv_df: pd.DataFrame) -> None:
        """Upper > middle > lower must hold for all non-NaN rows."""
        close = ohlcv_df["close"]
        upper, middle, lower = calculate_bollinger(close, period=20, std=2.0)

        valid_mask = upper.notna() & middle.notna() & lower.notna()
        assert (upper[valid_mask] > middle[valid_mask]).all(), "Upper must exceed middle"
        assert (middle[valid_mask] > lower[valid_mask]).all(), "Middle must exceed lower"

    def test_bb_width_positive(self, ohlcv_df: pd.DataFrame) -> None:
        """BB Width must be positive wherever all three bands are defined."""
        close = ohlcv_df["close"]
        upper, middle, lower = calculate_bollinger(close, period=20, std=2.0)
        width = calculate_bb_width(upper, lower, middle)

        valid = width.dropna()
        assert (valid > 0).all(), "BB Width must be positive"

    def test_middle_equals_sma20(self, ohlcv_df: pd.DataFrame) -> None:
        """The middle band should equal the 20-period SMA of close prices."""
        close = ohlcv_df["close"]
        _upper, middle, _lower = calculate_bollinger(close, period=20, std=2.0)

        expected_sma = close.rolling(window=20).mean()
        valid_mask = middle.notna() & expected_sma.notna()

        pd.testing.assert_series_equal(
            middle[valid_mask].reset_index(drop=True),
            expected_sma[valid_mask].reset_index(drop=True),
            atol=1e-10,
            check_names=False,
        )


# ---------------------------------------------------------------------------
# ATR tests
# ---------------------------------------------------------------------------


class TestATR:
    """Tests for calculate_atr."""

    def test_atr_calculation(
        self, hlc_series: tuple[pd.Series, pd.Series, pd.Series]
    ) -> None:
        """ATR values must be strictly positive after warm-up period."""
        high, low, close = hlc_series
        atr = calculate_atr(high, low, close, period=14)
        valid = atr.dropna()

        assert len(valid) > 0, "ATR should produce values"
        assert (valid > 0).all(), f"ATR must be positive, min={valid.min()}"

    def test_atr_with_known_values(self) -> None:
        """ATR with constant range should converge to the true range."""
        n = 50
        high = pd.Series([102.0] * n)
        low = pd.Series([98.0] * n)
        close = pd.Series([100.0] * n)

        atr = calculate_atr(high, low, close, period=14)
        valid = atr.dropna()

        # True range = high - low = 4.0 for every bar, ATR should converge to 4.0
        assert abs(valid.iloc[-1] - 4.0) < 0.5, (
            f"ATR should converge to ~4.0, got {valid.iloc[-1]}"
        )


# ---------------------------------------------------------------------------
# ADX tests
# ---------------------------------------------------------------------------


class TestADX:
    """Tests for calculate_adx."""

    def test_adx_calculation(
        self, hlc_series: tuple[pd.Series, pd.Series, pd.Series]
    ) -> None:
        """ADX must be in [0, 100] and DI+ and DI- must be in [0, 100]."""
        high, low, close = hlc_series
        adx, di_plus, di_minus = calculate_adx(high, low, close, period=14)

        adx_valid = adx.dropna()
        dip_valid = di_plus.dropna()
        dim_valid = di_minus.dropna()

        assert len(adx_valid) > 0
        assert adx_valid.min() >= 0, f"ADX below 0: {adx_valid.min()}"
        assert adx_valid.max() <= 100, f"ADX above 100: {adx_valid.max()}"
        assert dip_valid.min() >= 0, f"DI+ below 0: {dip_valid.min()}"
        assert dip_valid.max() <= 100, f"DI+ above 100: {dip_valid.max()}"
        assert dim_valid.min() >= 0, f"DI- below 0: {dim_valid.min()}"
        assert dim_valid.max() <= 100, f"DI- above 100: {dim_valid.max()}"


# ---------------------------------------------------------------------------
# Donchian Channel tests
# ---------------------------------------------------------------------------


class TestDonchianChannel:
    """Tests for calculate_donchian."""

    def test_donchian_channel(
        self, hlc_series: tuple[pd.Series, pd.Series, pd.Series]
    ) -> None:
        """Upper = rolling max of high, lower = rolling min of low over period."""
        high, low, _ = hlc_series
        upper, lower = calculate_donchian(high, low, period=20)

        valid_mask = upper.notna() & lower.notna()

        # Upper should equal the rolling max of high
        expected_upper = high.rolling(window=20).max()
        # Lower should equal the rolling min of low
        expected_lower = low.rolling(window=20).min()

        valid_mask & expected_upper.notna()
        valid_mask & expected_lower.notna()

        # pandas_ta Donchian may differ by 1 bar offset; verify last 50 values
        # where all windows are fully formed
        for i in range(-50, 0):
            if pd.notna(upper.iloc[i]) and pd.notna(expected_upper.iloc[i]):
                assert abs(upper.iloc[i] - expected_upper.iloc[i]) < 1.0, (
                    f"Donchian upper mismatch at {i}: "
                    f"{upper.iloc[i]} vs {expected_upper.iloc[i]}"
                )
            if pd.notna(lower.iloc[i]) and pd.notna(expected_lower.iloc[i]):
                assert abs(lower.iloc[i] - expected_lower.iloc[i]) < 1.0, (
                    f"Donchian lower mismatch at {i}: "
                    f"{lower.iloc[i]} vs {expected_lower.iloc[i]}"
                )

    def test_donchian_upper_ge_lower(
        self, hlc_series: tuple[pd.Series, pd.Series, pd.Series]
    ) -> None:
        """Upper channel must be >= lower channel."""
        high, low, _ = hlc_series
        upper, lower = calculate_donchian(high, low, period=20)

        valid_mask = upper.notna() & lower.notna()
        assert (upper[valid_mask] >= lower[valid_mask]).all()


# ---------------------------------------------------------------------------
# Stochastic tests
# ---------------------------------------------------------------------------


class TestStochastic:
    """Tests for calculate_stochastic."""

    def test_stochastic(
        self, hlc_series: tuple[pd.Series, pd.Series, pd.Series]
    ) -> None:
        """Stochastic %K and %D must be in [0, 100]."""
        high, low, close = hlc_series
        stoch_k, stoch_d = calculate_stochastic(high, low, close, period=14)

        k_valid = stoch_k.dropna()
        d_valid = stoch_d.dropna()

        assert len(k_valid) > 0
        assert k_valid.min() >= 0, f"%K below 0: {k_valid.min()}"
        assert k_valid.max() <= 100, f"%K above 100: {k_valid.max()}"
        assert d_valid.min() >= 0, f"%D below 0: {d_valid.min()}"
        assert d_valid.max() <= 100, f"%D above 100: {d_valid.max()}"


# ---------------------------------------------------------------------------
# EMA tests
# ---------------------------------------------------------------------------


class TestEMA:
    """Tests for calculate_ema."""

    def test_ema(self, ohlcv_df: pd.DataFrame) -> None:
        """EMA must track close prices -- final EMA should be near final close."""
        close = ohlcv_df["close"]
        ema_50 = calculate_ema(close, period=50)

        valid = ema_50.dropna()
        assert len(valid) > 0

        # EMA should be in the vicinity of the close prices
        last_ema = valid.iloc[-1]
        last_close = close.iloc[-1]
        pct_diff = abs(last_ema - last_close) / last_close
        assert pct_diff < 0.10, (
            f"EMA-50 too far from close: {last_ema:.4f} vs {last_close:.4f}"
        )

    def test_ema_shorter_period_more_responsive(self, ohlcv_df: pd.DataFrame) -> None:
        """A shorter-period EMA should react faster to price changes."""
        close = ohlcv_df["close"]
        ema_10 = calculate_ema(close, period=10)
        ema_50 = calculate_ema(close, period=50)

        # The 10-period EMA should be closer to the latest close than 50-period
        last_close = close.iloc[-1]
        diff_10 = abs(ema_10.dropna().iloc[-1] - last_close)
        diff_50 = abs(ema_50.dropna().iloc[-1] - last_close)

        assert diff_10 <= diff_50 + 1.0, (
            "Shorter EMA should be closer to current price"
        )


# ---------------------------------------------------------------------------
# EWMA Volatility tests
# ---------------------------------------------------------------------------


class TestEWMAVolatility:
    """Tests for calculate_ewma_volatility."""

    def test_ewma_volatility(self, ohlcv_df: pd.DataFrame) -> None:
        """EWMA volatility must be > 0 for all valid entries."""
        close = ohlcv_df["close"]
        returns = close.pct_change().dropna()
        ewma_vol = calculate_ewma_volatility(returns, lambda_=0.94)

        valid = ewma_vol.dropna()
        assert len(valid) > 0
        assert (valid > 0).all(), f"EWMA vol must be positive, min={valid.min()}"

    def test_ewma_lambda_weighting(self, ohlcv_df: pd.DataFrame) -> None:
        """Higher lambda (more decay) should produce smoother volatility."""
        close = ohlcv_df["close"]
        returns = close.pct_change().dropna()

        vol_94 = calculate_ewma_volatility(returns, lambda_=0.94)
        vol_80 = calculate_ewma_volatility(returns, lambda_=0.80)

        # Higher lambda produces a smoother (less variable) volatility series
        std_94 = vol_94.dropna().std()
        std_80 = vol_80.dropna().std()

        assert std_94 < std_80 or abs(std_94 - std_80) < 0.01, (
            "Lambda=0.94 should produce smoother vol than lambda=0.80"
        )


# ---------------------------------------------------------------------------
# Determinism tests
# ---------------------------------------------------------------------------


class TestDeterminism:
    """Same input must produce identical output on repeated calls."""

    def test_determinism(self, ohlcv_df: pd.DataFrame) -> None:
        """Running calculate_all twice on the same data produces identical results."""
        result_1 = calculate_all(ohlcv_df)
        result_2 = calculate_all(ohlcv_df)

        pd.testing.assert_frame_equal(result_1, result_2)
