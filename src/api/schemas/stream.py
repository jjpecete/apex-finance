"""SSE event payload schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class SignalNewPayload(BaseModel):
    """Payload for signal.new events."""

    id: str
    direction: str
    confidence: str
    pair: str


class PriceUpdatedPayload(BaseModel):
    """Payload for price.updated events."""

    pair: str
    price: str
    timestamp: datetime


class RegimeChangedPayload(BaseModel):
    """Payload for regime.changed events."""

    pair: str
    regime: str
    confidence: str
    detectors_agree: bool


class CycleCompletedPayload(BaseModel):
    """Payload for cycle.completed events."""

    signals_generated: int
    duration_seconds: float


class PortfolioUpdatedPayload(BaseModel):
    """Payload for portfolio.updated events."""

    balance: str
    nav: str
    drawdown_pct: str
