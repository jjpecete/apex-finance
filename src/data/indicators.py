"""Deterministic technical indicator calculations (T036).

All functions are pure: same input MUST produce same output.
Uses pandas-ta for core calculations where available, with manual
implementations for non-standard indicators (e.g. EWMA volatility).
"""

from __future__ import annotations

import pandas as pd
import pandas_ta as ta
import structlog

logger = structlog.get_logger("apex.data.indicators")


# ---------------------------------------------------------------------------
# Individual indicator functions
# ---------------------------------------------------------------------------


def calculate_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Calculate the Relative Strength Index.

    Parameters
    ----------
    close:
        Series of closing prices.
    period:
        Look-back period (default 14).

    Returns
    -------
    pd.Series
        RSI values in [0, 100].
    """
    result = ta.rsi(close, length=period)
    logger.debug("indicator_calculated", indicator="RSI", period=period)
    return result


def calculate_macd(
    close: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Calculate MACD line, signal line, and histogram.

    Parameters
    ----------
    close:
        Series of closing prices.
    fast:
        Fast EMA period (default 12).
    slow:
        Slow EMA period (default 26).
    signal:
        Signal EMA period (default 9).

    Returns
    -------
    tuple[pd.Series, pd.Series, pd.Series]
        (macd_line, signal_line, histogram).
    """
    macd_df = ta.macd(close, fast=fast, slow=slow, signal=signal)
    macd_line = macd_df.iloc[:, 0]
    signal_line = macd_df.iloc[:, 1]
    histogram = macd_df.iloc[:, 2]
    logger.debug(
        "indicator_calculated",
        indicator="MACD",
        fast=fast,
        slow=slow,
        signal=signal,
    )
    return macd_line, signal_line, histogram


def calculate_bollinger(
    close: pd.Series,
    period: int = 20,
    std: float = 2.0,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Calculate Bollinger Bands (upper, middle, lower).

    Parameters
    ----------
    close:
        Series of closing prices.
    period:
        Moving average look-back period (default 20).
    std:
        Number of standard deviations for the bands (default 2.0).

    Returns
    -------
    tuple[pd.Series, pd.Series, pd.Series]
        (upper_band, middle_band, lower_band).
    """
    bb_df = ta.bbands(close, length=period, std=std)
    lower = bb_df.iloc[:, 0]
    middle = bb_df.iloc[:, 1]
    upper = bb_df.iloc[:, 2]
    logger.debug(
        "indicator_calculated",
        indicator="Bollinger",
        period=period,
        std=std,
    )
    return upper, middle, lower


def calculate_bb_width(
    upper: pd.Series,
    lower: pd.Series,
    middle: pd.Series,
) -> pd.Series:
    """Calculate Bollinger Band Width: (upper - lower) / middle.

    Parameters
    ----------
    upper:
        Upper Bollinger Band.
    lower:
        Lower Bollinger Band.
    middle:
        Middle Bollinger Band (SMA).

    Returns
    -------
    pd.Series
        BB Width ratio.
    """
    result = (upper - lower) / middle
    logger.debug("indicator_calculated", indicator="BB_Width")
    return result


def calculate_atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> pd.Series:
    """Calculate Average True Range.

    Parameters
    ----------
    high:
        Series of high prices.
    low:
        Series of low prices.
    close:
        Series of closing prices.
    period:
        Look-back period (default 14).

    Returns
    -------
    pd.Series
        ATR values.
    """
    result = ta.atr(high, low, close, length=period)
    logger.debug("indicator_calculated", indicator="ATR", period=period)
    return result


def calculate_adx(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Calculate ADX with DI+ and DI-.

    Parameters
    ----------
    high:
        Series of high prices.
    low:
        Series of low prices.
    close:
        Series of closing prices.
    period:
        Look-back period (default 14).

    Returns
    -------
    tuple[pd.Series, pd.Series, pd.Series]
        (adx, di_plus, di_minus).
    """
    adx_df = ta.adx(high, low, close, length=period)
    adx = adx_df.iloc[:, 0]
    di_plus = adx_df.iloc[:, 1]
    di_minus = adx_df.iloc[:, 2]
    logger.debug("indicator_calculated", indicator="ADX", period=period)
    return adx, di_plus, di_minus


def calculate_donchian(
    high: pd.Series,
    low: pd.Series,
    period: int = 20,
) -> tuple[pd.Series, pd.Series]:
    """Calculate Donchian Channel (upper and lower).

    Parameters
    ----------
    high:
        Series of high prices.
    low:
        Series of low prices.
    period:
        Look-back period (default 20).

    Returns
    -------
    tuple[pd.Series, pd.Series]
        (upper_channel, lower_channel).
    """
    dc_df = ta.donchian(high, low, lower_length=period, upper_length=period)
    lower = dc_df.iloc[:, 0]
    dc_df.iloc[:, 1]
    upper = dc_df.iloc[:, 2]
    logger.debug("indicator_calculated", indicator="Donchian", period=period)
    return upper, lower


def calculate_stochastic(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
    smooth_k: int = 3,
    smooth_d: int = 3,
) -> tuple[pd.Series, pd.Series]:
    """Calculate Stochastic Oscillator (%K and %D).

    Parameters
    ----------
    high:
        Series of high prices.
    low:
        Series of low prices.
    close:
        Series of closing prices.
    period:
        Look-back period (default 14).
    smooth_k:
        %K smoothing period (default 3).
    smooth_d:
        %D smoothing period (default 3).

    Returns
    -------
    tuple[pd.Series, pd.Series]
        (stoch_k, stoch_d).
    """
    stoch_df = ta.stoch(
        high, low, close, k=period, d=smooth_d, smooth_k=smooth_k
    )
    stoch_k = stoch_df.iloc[:, 0]
    stoch_d = stoch_df.iloc[:, 1]
    logger.debug(
        "indicator_calculated",
        indicator="Stochastic",
        period=period,
        smooth_k=smooth_k,
        smooth_d=smooth_d,
    )
    return stoch_k, stoch_d


def calculate_ema(close: pd.Series, period: int) -> pd.Series:
    """Calculate Exponential Moving Average.

    Parameters
    ----------
    close:
        Series of closing prices.
    period:
        EMA period.

    Returns
    -------
    pd.Series
        EMA values.
    """
    result = ta.ema(close, length=period)
    logger.debug("indicator_calculated", indicator="EMA", period=period)
    return result


def calculate_ewma_volatility(
    returns: pd.Series,
    lambda_: float = 0.94,
) -> pd.Series:
    """Calculate EWMA volatility (RiskMetrics style, FR-028).

    Implements the exponentially weighted moving average variance estimator:
        sigma^2_t = lambda * sigma^2_{t-1} + (1 - lambda) * r^2_{t-1}

    Parameters
    ----------
    returns:
        Series of log returns.
    lambda_:
        Decay factor (default 0.94 per RiskMetrics).

    Returns
    -------
    pd.Series
        Annualized EWMA volatility (sqrt of variance * 252).
    """
    squared_returns = returns ** 2
    n = len(returns)
    variance = pd.Series(index=returns.index, dtype=float)

    # Seed with the first squared return
    variance.iloc[0] = squared_returns.iloc[0]

    for i in range(1, n):
        variance.iloc[i] = (
            lambda_ * variance.iloc[i - 1]
            + (1.0 - lambda_) * squared_returns.iloc[i - 1]
        )

    # Annualise: sqrt(daily_variance * 252)
    annualized_vol = (variance * 252).pow(0.5)

    logger.debug(
        "indicator_calculated",
        indicator="EWMA_Volatility",
        lambda_=lambda_,
        points=n,
    )
    return annualized_vol


# ---------------------------------------------------------------------------
# Composite calculator
# ---------------------------------------------------------------------------


def calculate_all(df: pd.DataFrame) -> pd.DataFrame:
    """Compute all technical indicators and append them to *df*.

    The input DataFrame must contain columns:
    ``[timestamp, open, high, low, close, volume]``.

    Parameters
    ----------
    df:
        OHLCV DataFrame.

    Returns
    -------
    pd.DataFrame
        A copy of *df* with all indicator columns added.
    """
    result = df.copy()

    close = result["close"]
    high = result["high"]
    low = result["low"]

    # RSI
    result["rsi_14"] = calculate_rsi(close, period=14)

    # MACD
    macd_line, macd_signal, macd_hist = calculate_macd(close)
    result["macd_line"] = macd_line
    result["macd_signal"] = macd_signal
    result["macd_histogram"] = macd_hist

    # Bollinger Bands
    bb_upper, bb_middle, bb_lower = calculate_bollinger(close)
    result["bb_upper"] = bb_upper
    result["bb_middle"] = bb_middle
    result["bb_lower"] = bb_lower
    result["bb_width"] = calculate_bb_width(bb_upper, bb_lower, bb_middle)

    # ATR
    result["atr_14"] = calculate_atr(high, low, close, period=14)

    # ADX + DI
    adx, di_plus, di_minus = calculate_adx(high, low, close, period=14)
    result["adx_14"] = adx
    result["di_plus"] = di_plus
    result["di_minus"] = di_minus

    # Donchian Channel
    dc_upper, dc_lower = calculate_donchian(high, low, period=20)
    result["donchian_upper"] = dc_upper
    result["donchian_lower"] = dc_lower

    # Stochastic
    stoch_k, stoch_d = calculate_stochastic(high, low, close)
    result["stoch_k"] = stoch_k
    result["stoch_d"] = stoch_d

    # EMAs
    result["ema_50"] = calculate_ema(close, period=50)
    result["ema_200"] = calculate_ema(close, period=200)

    # EWMA Volatility (needs log returns)
    log_returns = close.pct_change()
    result["ewma_volatility"] = calculate_ewma_volatility(log_returns)

    logger.info(
        "all_indicators_calculated",
        rows=len(result),
        indicator_columns=len(result.columns) - len(df.columns),
    )
    return result
