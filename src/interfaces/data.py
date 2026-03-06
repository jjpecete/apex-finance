"""Data provider and indicator calculator protocol interfaces (T013).

Defines contracts for market data ingestion, indicator calculation,
and the composite DataSnapshot used by all downstream agents.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from datetime import datetime
    from decimal import Decimal

    from src.interfaces.signals import RegimeState

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class OHLCVBar:
    """Single OHLCV candlestick bar."""

    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int | None = None


@dataclass
class IndicatorSet:
    """Pre-computed technical indicators for a given bar series."""

    rsi_14: Decimal | None = None
    macd_line: Decimal | None = None
    macd_signal: Decimal | None = None
    macd_histogram: Decimal | None = None
    ema_50: Decimal | None = None
    ema_200: Decimal | None = None
    bb_upper: Decimal | None = None
    bb_middle: Decimal | None = None
    bb_lower: Decimal | None = None
    bb_width: Decimal | None = None
    atr_14: Decimal | None = None
    adx_14: Decimal | None = None
    di_plus: Decimal | None = None
    di_minus: Decimal | None = None
    donchian_high: Decimal | None = None
    donchian_low: Decimal | None = None
    stoch_k: Decimal | None = None
    stoch_d: Decimal | None = None


@dataclass
class MacroContext:
    """Key macro-economic data points relevant to FX positioning."""

    fed_funds_rate: Decimal | None = None
    ecb_deposit_rate: Decimal | None = None
    us_cpi_yoy: Decimal | None = None
    eu_cpi_yoy: Decimal | None = None
    us_gdp_qoq: Decimal | None = None
    eu_gdp_qoq: Decimal | None = None
    rate_differential: Decimal | None = None  # fed - ecb


@dataclass
class SentimentData:
    """Positioning and sentiment metrics."""

    cot_net_speculative: int | None = None
    cot_net_spec_pct_52w: Decimal | None = None
    retail_long_pct: Decimal | None = None
    retail_short_pct: Decimal | None = None
    news_sentiment_avg: Decimal | None = None


@dataclass
class CrossAssetData:
    """Cross-asset signals (rates, equities, commodities, vol)."""

    dxy: Decimal | None = None
    us10y: Decimal | None = None
    de10y: Decimal | None = None
    xau_usd: Decimal | None = None
    sp500_return_mtd: Decimal | None = None
    stoxx600_return_mtd: Decimal | None = None
    vrp_zscore: Decimal | None = None
    em_stress_flag: bool = False


@dataclass
class DataSnapshot:
    """Complete market snapshot consumed by signal generators."""

    ohlcv_h1: list[OHLCVBar]
    ohlcv_h4: list[OHLCVBar]
    ohlcv_d: list[OHLCVBar]
    indicators: IndicatorSet
    macro: MacroContext
    sentiment: SentimentData
    cross_asset: CrossAssetData
    regime: RegimeState
    timestamp: datetime


# ---------------------------------------------------------------------------
# Protocol interfaces
# ---------------------------------------------------------------------------


@runtime_checkable
class DataProvider(Protocol):
    """Contract for fetching raw and enriched market data."""

    def fetch_ohlcv(
        self, pair: str, timeframe: str, count: int = 500
    ) -> list[OHLCVBar]: ...

    def fetch_macro(self) -> MacroContext: ...

    def fetch_sentiment(self, pair: str) -> SentimentData: ...

    def fetch_cross_asset(self) -> CrossAssetData: ...

    def build_snapshot(self, pair: str) -> DataSnapshot: ...


@runtime_checkable
class IndicatorCalculator(Protocol):
    """Contract for computing technical indicators from bar data."""

    def calculate_all(self, bars: list[OHLCVBar]) -> IndicatorSet: ...

    def calculate_donchian(
        self, bars: list[OHLCVBar], period: int = 20
    ) -> tuple[Decimal, Decimal]: ...

    def calculate_atr(
        self, bars: list[OHLCVBar], period: int = 14
    ) -> Decimal: ...
