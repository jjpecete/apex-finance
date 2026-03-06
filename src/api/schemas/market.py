"""Market data response schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class CandleBarResponse(BaseModel):
    """Single OHLCV bar."""

    timestamp: datetime
    open: str
    high: str
    low: str
    close: str
    volume: int | None = None


class CandleListResponse(BaseModel):
    """Candle data response."""

    pair: str
    timeframe: str
    data: list[CandleBarResponse]


class IndicatorSetResponse(BaseModel):
    """All 18 technical indicators."""

    pair: str
    timeframe: str
    timestamp: datetime | None = None
    indicators: dict[str, str | None]


class RegimeResponse(BaseModel):
    """Regime classification response."""

    pair: str
    regime: str
    confidence: str | None = None
    adx_value: str | None = None
    hmm_state: int | None = None
    detectors_agree: bool | None = None
    updated_at: datetime | None = None
