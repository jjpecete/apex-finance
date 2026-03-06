"""LLM status response schemas."""

from __future__ import annotations

from pydantic import BaseModel


class CBSentenceResponse(BaseModel):
    """Single sentence from CB classification."""

    sentence: str
    label: str
    confidence: float


class CBClassificationResponse(BaseModel):
    """Central Bank text classification result."""

    label: str
    score: float
    confidence: float
    sentences: list[CBSentenceResponse]


class SentimentDetailResponse(BaseModel):
    """Individual headline sentiment score."""

    headline: str
    score: float
    label: str


class SelfConsistencyResponse(BaseModel):
    """Self-consistency check result."""

    label: str
    score: float
    confidence: float
    agreement: float
    n_runs: int
    passed: bool


class ConfidenceModulationResponse(BaseModel):
    """Confidence modulation breakdown."""

    base_confidence: float
    adjustment: float
    final_confidence: float
    cb_contribution: float
    sentiment_contribution: float
    consistency_contribution: float
    skipped: bool
    skip_reason: str | None = None


class LLMStatusResponse(BaseModel):
    """Response from GET /api/llm/status."""

    cb_classification: CBClassificationResponse | None = None
    sentiment_details: list[SentimentDetailResponse] = []
    sentiment_aggregate: float | None = None
    self_consistency: SelfConsistencyResponse | None = None
    confidence_modulation: ConfidenceModulationResponse | None = None
    models_loaded: list[str] = []
    timestamp: str | None = None
