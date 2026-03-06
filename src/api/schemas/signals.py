"""Signal-related Pydantic schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from src.api.schemas.common import PaginatedResponse


class ComponentScoresResponse(BaseModel):
    """Component scores breakdown."""

    technical: str | None = None
    macro: str | None = None
    cross_asset: str | None = None
    sentiment: str | None = None
    meta_label: str | None = None
    llm_modulation: str | None = None


class AgentReasoningResponse(BaseModel):
    """Agent reasoning entry."""

    agent_name: str
    role: str
    input_summary: str | None = None
    output: str
    model_used: str | None = None
    tokens_used: int | None = None
    cost_usd: str | None = None


class SignalSummaryResponse(BaseModel):
    """Signal summary for list view."""

    id: int
    created_at: datetime
    pair: str
    direction: str
    entry_price: str | None = None
    stop_loss: str | None = None
    take_profit: str | None = None
    confidence: str | None = None
    regime: str
    status: str
    strategy_id: str | None = None


class SignalDetailResponse(SignalSummaryResponse):
    """Full signal detail including component scores and reasoning."""

    position_size: str | None = None
    final_confidence: str | None = None
    technical_score: str | None = None
    macro_score: str | None = None
    cross_asset_score: str | None = None
    sentiment_score: str | None = None
    llm_conviction: str | None = None
    component_scores: ComponentScoresResponse
    reasoning: list[AgentReasoningResponse]


class SignalListResponse(PaginatedResponse[SignalSummaryResponse]):
    """Paginated signal list response."""

    pass


class SignalActionResponse(BaseModel):
    """Response after approve/reject/modify action."""

    id: int
    status: str
    updated_at: datetime


class RejectRequest(BaseModel):
    """Request body for rejecting a signal."""

    reason: str


class ModifyRequest(BaseModel):
    """Request body for modifying a signal."""

    stop_loss: str | None = None
    take_profit: str | None = None
