"""Shared pytest fixtures for the APEX trading platform (T022).

Provides reusable database sessions, sample domain objects, and mock
API responses for unit and integration tests.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.data.models import Base
from src.interfaces.data import (
    CrossAssetData,
    DataSnapshot,
    IndicatorSet,
    MacroContext,
    OHLCVBar,
    SentimentData,
)
from src.interfaces.signals import (
    ComponentScores,
    RegimeState,
    RegimeType,
    Signal,
    SignalDirection,
    SignalStatus,
)

# ---------------------------------------------------------------------------
# Database fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def db_engine():
    """Create an in-memory SQLite engine and initialize all tables once."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    """Provide a transactional database session that rolls back after each test."""
    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


# ---------------------------------------------------------------------------
# Market data fixtures
# ---------------------------------------------------------------------------

_BASE_PRICE = Decimal("1.08500")
_BASE_TIME = datetime(2026, 3, 1, 0, 0, 0, tzinfo=UTC)


@pytest.fixture()
def sample_ohlcv_bars() -> list[OHLCVBar]:
    """Generate 100 realistic EUR/USD H1 OHLCV bars."""
    bars: list[OHLCVBar] = []
    price = _BASE_PRICE

    for i in range(100):
        # Small random-ish walk based on index parity
        delta = Decimal("0.00050") if i % 3 == 0 else Decimal("-0.00030")
        open_ = price
        high = open_ + Decimal("0.00120")
        low = open_ - Decimal("0.00080")
        close = open_ + delta
        volume = 1200 + (i * 7) % 500

        bars.append(
            OHLCVBar(
                timestamp=_BASE_TIME + timedelta(hours=i),
                open=open_,
                high=high,
                low=low,
                close=close,
                volume=volume,
            )
        )
        price = close

    return bars


@pytest.fixture()
def sample_indicators() -> IndicatorSet:
    """Realistic IndicatorSet for EUR/USD in a mild uptrend."""
    return IndicatorSet(
        rsi_14=Decimal("56.42"),
        macd_line=Decimal("0.000230"),
        macd_signal=Decimal("0.000180"),
        macd_histogram=Decimal("0.000050"),
        ema_50=Decimal("1.08320"),
        ema_200=Decimal("1.07850"),
        bb_upper=Decimal("1.09100"),
        bb_middle=Decimal("1.08500"),
        bb_lower=Decimal("1.07900"),
        bb_width=Decimal("0.011070"),
        atr_14=Decimal("0.00650"),
        adx_14=Decimal("28.50"),
        di_plus=Decimal("24.30"),
        di_minus=Decimal("18.70"),
        donchian_high=Decimal("1.09200"),
        donchian_low=Decimal("1.07800"),
        stoch_k=Decimal("62.15"),
        stoch_d=Decimal("58.90"),
    )


@pytest.fixture()
def sample_macro() -> MacroContext:
    """Realistic MacroContext reflecting a rate-differential environment."""
    return MacroContext(
        fed_funds_rate=Decimal("5.25"),
        ecb_deposit_rate=Decimal("4.00"),
        us_cpi_yoy=Decimal("3.20"),
        eu_cpi_yoy=Decimal("2.80"),
        us_gdp_qoq=Decimal("2.10"),
        eu_gdp_qoq=Decimal("0.30"),
        rate_differential=Decimal("1.25"),
    )


@pytest.fixture()
def sample_signal() -> Signal:
    """A complete Signal dataclass for a EUR/USD long trade."""
    now = datetime.now(tz=UTC)
    return Signal(
        id=uuid4(),
        timestamp=now,
        direction=SignalDirection.LONG,
        entry_price=Decimal("1.08500"),
        stop_loss=Decimal("1.07200"),
        take_profit=Decimal("1.11100"),
        position_size_units=10_000,
        position_size_pct=Decimal("0.015"),
        confidence=Decimal("0.7200"),
        regime="trending",
        status=SignalStatus.GENERATED,
        component_scores=ComponentScores(
            technical=Decimal("0.75"),
            macro=Decimal("0.60"),
            sentiment=Decimal("0.55"),
            cross_asset=Decimal("0.65"),
            meta_label=Decimal("0.70"),
            llm_modulation=Decimal("0.05"),
        ),
        strategy_id="strategy_a",
        timeframe="H4",
        risk_reward_ratio=Decimal("2.00"),
        expected_value=Decimal("0.0120"),
        expiry=now + timedelta(hours=8),
    )


@pytest.fixture()
def sample_snapshot(
    sample_ohlcv_bars: list[OHLCVBar],
    sample_indicators: IndicatorSet,
    sample_macro: MacroContext,
) -> DataSnapshot:
    """Complete DataSnapshot with all sub-components populated."""
    return DataSnapshot(
        ohlcv_h1=sample_ohlcv_bars,
        ohlcv_h4=sample_ohlcv_bars[:25],  # subset for H4
        ohlcv_d=sample_ohlcv_bars[:5],  # subset for daily
        indicators=sample_indicators,
        macro=sample_macro,
        sentiment=SentimentData(
            cot_net_speculative=12_500,
            cot_net_spec_pct_52w=Decimal("65.00"),
            retail_long_pct=Decimal("42.50"),
            retail_short_pct=Decimal("57.50"),
            news_sentiment_avg=Decimal("0.1200"),
        ),
        cross_asset=CrossAssetData(
            dxy=Decimal("104.250"),
            us10y=Decimal("4.350"),
            de10y=Decimal("2.450"),
            xau_usd=Decimal("2025.50"),
            sp500_return_mtd=Decimal("0.0120"),
            stoxx600_return_mtd=Decimal("0.0080"),
            vrp_zscore=Decimal("0.45"),
            em_stress_flag=False,
        ),
        regime=RegimeState(
            regime=RegimeType.TRENDING,
            confidence=Decimal("0.82"),
            adx_value=Decimal("28.50"),
            detectors_agree=True,
        ),
        timestamp=datetime.now(tz=UTC),
    )


# ---------------------------------------------------------------------------
# Mock OANDA API responses
# ---------------------------------------------------------------------------


@pytest.fixture()
def mock_oanda_candles_response() -> dict:
    """Dict matching the OANDA v3 /instruments/{instrument}/candles response shape."""
    base_time = _BASE_TIME
    candles = []
    for i in range(5):
        ts = base_time + timedelta(hours=i)
        candles.append(
            {
                "complete": True,
                "volume": 1200 + i * 50,
                "time": ts.strftime("%Y-%m-%dT%H:%M:%S.000000000Z"),
                "mid": {
                    "o": f"{1.08500 + i * 0.00010:.5f}",
                    "h": f"{1.08620 + i * 0.00010:.5f}",
                    "l": f"{1.08420 + i * 0.00010:.5f}",
                    "c": f"{1.08550 + i * 0.00010:.5f}",
                },
            }
        )

    return {
        "instrument": "EUR_USD",
        "granularity": "H1",
        "candles": candles,
    }


@pytest.fixture()
def mock_oanda_account_response() -> dict:
    """Dict matching the OANDA v3 /accounts/{id}/summary response shape."""
    return {
        "account": {
            "id": "101-001-12345678-001",
            "currency": "USD",
            "balance": "50000.0000",
            "unrealizedPL": "125.3500",
            "realizedPL": "1250.7500",
            "pl": "1376.1000",
            "marginUsed": "1500.0000",
            "marginAvailable": "48500.0000",
            "positionValue": "30000.0000",
            "marginCloseoutUnrealizedPL": "125.3500",
            "marginCloseoutNAV": "50125.3500",
            "marginCloseoutMarginUsed": "1500.0000",
            "marginCloseoutPercent": "0.01497",
            "openTradeCount": 2,
            "openPositionCount": 2,
            "pendingOrderCount": 1,
            "hedgingEnabled": False,
            "lastTransactionID": "6789",
            "alias": "APEX-Practice",
            "createdByUserID": 12345678,
            "createdTime": "2025-01-15T10:00:00.000000000Z",
            "financing": "-12.5000",
            "NAV": "50125.3500",
        }
    }
