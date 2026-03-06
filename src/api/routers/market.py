"""Market data endpoints: candles, indicators, regime."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from src.api.deps import get_db_session
from src.api.schemas.market import (
    CandleBarResponse,
    CandleListResponse,
    IndicatorSetResponse,
    RegimeResponse,
)
from src.data.repository import get_candles, get_latest_regime

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/candles", response_model=CandleListResponse)
async def get_market_candles(
    pair: str = Query(default="EUR_USD"),
    timeframe: str = Query(default="H4"),
    count: int = Query(default=100, le=500),
    session: Session = Depends(get_db_session),
) -> CandleListResponse:
    """Return OHLCV candle data."""
    candles = get_candles(session, pair, timeframe, count)
    data = [
        CandleBarResponse(
            timestamp=c.timestamp,
            open=str(c.open),
            high=str(c.high),
            low=str(c.low),
            close=str(c.close),
            volume=c.tick_volume,
        )
        for c in reversed(candles)  # oldest first
    ]
    return CandleListResponse(pair=pair, timeframe=timeframe, data=data)


@router.get("/indicators", response_model=IndicatorSetResponse)
async def get_market_indicators(
    pair: str = Query(default="EUR_USD"),
    timeframe: str = Query(default="H4"),
    session: Session = Depends(get_db_session),
) -> IndicatorSetResponse:
    """Return latest technical indicator values."""
    from sqlalchemy import desc, select

    from src.data.models import TechnicalIndicator

    stmt = (
        select(TechnicalIndicator)
        .where(TechnicalIndicator.pair == pair, TechnicalIndicator.timeframe == timeframe)
        .order_by(desc(TechnicalIndicator.timestamp))
        .limit(1)
    )
    ind = session.scalars(stmt).first()
    if ind is None:
        return IndicatorSetResponse(pair=pair, timeframe=timeframe, indicators={})

    indicators = {
        "rsi_14": str(ind.rsi_14),
        "macd_line": str(ind.macd_line),
        "macd_signal": str(ind.macd_signal),
        "macd_histogram": str(ind.macd_histogram),
        "ema_50": str(ind.ema_50),
        "ema_200": str(ind.ema_200),
        "bb_upper": str(ind.bb_upper),
        "bb_middle": str(ind.bb_middle),
        "bb_lower": str(ind.bb_lower),
        "bb_width": str(ind.bb_width),
        "atr_14": str(ind.atr_14),
        "adx_14": str(ind.adx_14),
        "stoch_k": str(ind.stoch_k),
        "stoch_d": str(ind.stoch_d),
    }
    return IndicatorSetResponse(
        pair=pair,
        timeframe=timeframe,
        timestamp=ind.timestamp,
        indicators=indicators,
    )


@router.get("/regime", response_model=RegimeResponse)
async def get_market_regime(
    pair: str = Query(default="EUR_USD"),
    session: Session = Depends(get_db_session),
) -> RegimeResponse:
    """Return current regime classification."""
    regime = get_latest_regime(session, pair)
    if regime is None:
        return RegimeResponse(pair=pair, regime="unknown")

    return RegimeResponse(
        pair=pair,
        regime=regime.regime,
        confidence=str(regime.primary_confidence) if regime.primary_confidence else None,
        adx_value=str(regime.adx_value) if regime.adx_value else None,
        hmm_state=regime.hmm_state,
        detectors_agree=regime.detectors_agree,
        updated_at=regime.timestamp,
    )
