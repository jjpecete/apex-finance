"""Trade response schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from src.api.schemas.common import PaginatedResponse


class TradeResponse(BaseModel):
    """Trade summary for list view."""

    id: int
    signal_id: int
    pair: str
    direction: str
    entry_price: str
    exit_price: str | None = None
    stop_loss: str | None = None
    take_profit: str | None = None
    position_size: str | None = None
    pnl_pips: str | None = None
    pnl_usd: str | None = None
    status: str
    entry_time: datetime
    exit_time: datetime | None = None
    exit_reason: str | None = None


class ReflectionResponse(BaseModel):
    """Post-trade reflection."""

    reflection_text: str
    most_predictive: str | None = None
    least_predictive: str | None = None
    weights_before: dict | None = None
    weights_after: dict | None = None
    lesson_summary: str


class TradeDetailResponse(TradeResponse):
    """Full trade detail with optional reflection."""

    reflection: ReflectionResponse | None = None


class TradeListResponse(PaginatedResponse[TradeResponse]):
    """Paginated trade list response."""

    pass
