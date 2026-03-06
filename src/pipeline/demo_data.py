"""Demo data pipeline: generates synthetic EUR/USD candles for offline testing."""

from __future__ import annotations

import math
import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pandas as pd
import structlog

from src.data.indicators import calculate_all
from src.interfaces.data import (
    CrossAssetData,
    DataSnapshot,
    MacroContext,
    OHLCVBar,
    SentimentData,
)
from src.pipeline.data_pipeline import _df_to_indicator_set, _to_regime_state
from src.regime.adx_detector import ADXRegimeDetector

logger = structlog.get_logger(__name__)

# Realistic EUR/USD parameters
_BASE_PRICE = 1.0750
_DAILY_VOL = 0.004


def _generate_trending_candles(
    count: int,
    interval_hours: int,
    base_price: float = _BASE_PRICE,
) -> tuple[pd.DataFrame, list[OHLCVBar]]:
    """Generate synthetic candles that produce a TRENDING regime.

    Structure:
    - First 70% of bars: sideways/ranging to build indicator history
    - Last 30% of bars: strong uptrend to push ADX > 25 and trigger
      a Donchian breakout
    """
    rng = random.Random(123)
    now = datetime.now(UTC)

    rows = []
    bars: list[OHLCVBar] = []
    price = base_price

    vol = _DAILY_VOL * math.sqrt(interval_hours / 24.0)
    trend_start = int(count * 0.70)

    for i in range(count):
        ts = now - timedelta(hours=(count - i) * interval_hours)

        if i < trend_start:
            # Ranging phase: mean-reverting with occasional vol spikes
            # so that BB width percentile stays lower in the trend phase
            drift = -0.05 * (price - base_price)
            spike = 2.5 if (i % 30 < 3) else 1.0  # vol spikes every ~30 bars
            change = drift + rng.gauss(0, vol * 0.7 * spike)
        else:
            # Trending phase: smooth, consistent upward drift
            progress = (i - trend_start) / (count - trend_start)
            drift_strength = 0.0006 + 0.0002 * progress
            change = drift_strength + rng.gauss(0, vol * 0.3)

        open_p = price
        intra_vol = vol * (0.8 if i < trend_start else 0.25)
        high_p = open_p + abs(rng.gauss(0, intra_vol))
        low_p = open_p - abs(rng.gauss(0, intra_vol))
        close_p = open_p + change
        high_p = max(high_p, open_p, close_p)
        low_p = min(low_p, open_p, close_p)
        vol_bar = rng.randint(800, 4000)

        rows.append({
            "timestamp": ts,
            "open": round(open_p, 5),
            "high": round(high_p, 5),
            "low": round(low_p, 5),
            "close": round(close_p, 5),
            "volume": vol_bar,
        })

        bars.append(OHLCVBar(
            timestamp=ts,
            open=Decimal(f"{open_p:.5f}"),
            high=Decimal(f"{high_p:.5f}"),
            low=Decimal(f"{low_p:.5f}"),
            close=Decimal(f"{close_p:.5f}"),
            volume=vol_bar,
        ))

        price = close_p

    df = pd.DataFrame(rows)
    return df, bars


class DemoDataPipeline:
    """Generates synthetic trending data for demo mode — no OANDA needed."""

    def __init__(self) -> None:
        self._regime_detector = ADXRegimeDetector()

    def build_snapshot(self, pair: str = "EUR_USD") -> DataSnapshot:
        """Build a DataSnapshot with synthetic trending data."""
        logger.info("building_demo_snapshot", pair=pair)

        # Generate candles for 3 timeframes (all with trend)
        _df_h1, bars_h1 = _generate_trending_candles(500, interval_hours=1)
        df_h4, bars_h4 = _generate_trending_candles(500, interval_hours=4)
        _df_d, bars_d = _generate_trending_candles(500, interval_hours=24)

        # Calculate indicators on H4
        df_indicators = calculate_all(df_h4)

        # Detect regime
        regime_str, confidence = self._regime_detector.detect_from_indicators(
            df_indicators
        )
        last_row = df_indicators.iloc[-1]
        adx_val = float(last_row["adx_14"]) if pd.notna(last_row["adx_14"]) else None
        regime_state = _to_regime_state(regime_str, confidence, adx_val)

        # Extract indicators
        indicators = _df_to_indicator_set(df_indicators)

        logger.info(
            "demo_regime_detected",
            regime=regime_state.regime.value,
            adx=float(regime_state.adx_value) if regime_state.adx_value else 0,
            confidence=float(regime_state.confidence),
            donchian_high=str(indicators.donchian_high),
            donchian_low=str(indicators.donchian_low),
            close=str(bars_h4[-1].close),
        )

        snapshot = DataSnapshot(
            ohlcv_h1=bars_h1,
            ohlcv_h4=bars_h4,
            ohlcv_d=bars_d,
            indicators=indicators,
            macro=MacroContext(
                fed_funds_rate=Decimal("5.25"),
                ecb_deposit_rate=Decimal("3.75"),
                rate_differential=Decimal("1.50"),
            ),
            sentiment=SentimentData(),
            cross_asset=CrossAssetData(),
            regime=regime_state,
            timestamp=datetime.now(UTC),
        )

        logger.info(
            "demo_snapshot_built",
            pair=pair,
            regime=regime_state.regime.value,
            confidence=float(regime_state.confidence),
        )
        return snapshot
