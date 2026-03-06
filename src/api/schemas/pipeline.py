"""Pipeline trigger and cycle response schemas."""

from __future__ import annotations

from pydantic import BaseModel


class PipelineSignalSummary(BaseModel):
    """Brief signal info in pipeline response."""

    id: str
    direction: str
    confidence: str
    status: str


class PipelinePortfolioSummary(BaseModel):
    """Brief portfolio info in pipeline response."""

    balance: str
    nav: str


class PipelineTriggerResponse(BaseModel):
    """Response from POST /api/pipeline/trigger."""

    status: str
    signals_generated: int
    signals: list[PipelineSignalSummary]
    regime: str | None = None
    portfolio: PipelinePortfolioSummary | None = None
    duration_seconds: float


class PipelineStageResponse(BaseModel):
    """Individual pipeline stage result."""

    name: str
    status: str
    duration_ms: float
    outputs: dict = {}
    filter_reason: str | None = None


class PipelineCycleResponse(BaseModel):
    """Response from GET /api/pipeline/last-cycle."""

    timestamp: str | None = None
    duration_seconds: float | None = None
    signals_generated: int = 0
    stages: list[PipelineStageResponse] = []
