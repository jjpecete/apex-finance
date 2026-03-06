"""LLM status endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from src.api.deps import get_orchestrator
from src.api.schemas.llm import (
    CBClassificationResponse,
    CBSentenceResponse,
    ConfidenceModulationResponse,
    LLMStatusResponse,
    SelfConsistencyResponse,
    SentimentDetailResponse,
)
from src.pipeline.orchestrator import PipelineOrchestrator

router = APIRouter(prefix="/api/llm", tags=["llm"])


@router.get("/status", response_model=LLMStatusResponse)
async def get_llm_status(
    orchestrator: PipelineOrchestrator = Depends(get_orchestrator),
) -> LLMStatusResponse:
    """Return the latest LLM pipeline status."""
    data = orchestrator.last_llm_status
    if data is None:
        return LLMStatusResponse()

    # CB classification
    cb_raw = data.get("cb_classification")
    cb_classification = None
    if cb_raw is not None:
        sentences = [
            CBSentenceResponse(
                sentence=s.get("sentence", ""),
                label=s.get("label", ""),
                confidence=s.get("confidence", 0.0),
            )
            for s in cb_raw.get("sentences", [])
        ]
        cb_classification = CBClassificationResponse(
            label=cb_raw.get("label", ""),
            score=cb_raw.get("score", 0.0),
            confidence=cb_raw.get("confidence", 0.0),
            sentences=sentences,
        )

    # Sentiment details
    sentiment_details = [
        SentimentDetailResponse(
            headline=s.get("headline", ""),
            score=s.get("score", 0.0),
            label=s.get("label", ""),
        )
        for s in data.get("sentiment_details", [])
    ]

    # Self-consistency
    sc_raw = data.get("self_consistency")
    self_consistency = None
    if sc_raw is not None:
        self_consistency = SelfConsistencyResponse(
            label=sc_raw.get("label", ""),
            score=sc_raw.get("score", 0.0),
            confidence=sc_raw.get("confidence", 0.0),
            agreement=sc_raw.get("agreement", 0.0),
            n_runs=sc_raw.get("n_runs", 0),
            passed=sc_raw.get("passed", False),
        )

    # Confidence modulation
    cm_raw = data.get("confidence_modulation")
    confidence_modulation = None
    if cm_raw is not None:
        confidence_modulation = ConfidenceModulationResponse(
            base_confidence=cm_raw.get("base_confidence", 0.0),
            adjustment=cm_raw.get("adjustment", 0.0),
            final_confidence=cm_raw.get("final_confidence", 0.0),
            cb_contribution=cm_raw.get("cb_contribution", 0.0),
            sentiment_contribution=cm_raw.get("sentiment_contribution", 0.0),
            consistency_contribution=cm_raw.get("consistency_contribution", 0.0),
            skipped=cm_raw.get("skipped", False),
            skip_reason=cm_raw.get("skip_reason"),
        )

    return LLMStatusResponse(
        cb_classification=cb_classification,
        sentiment_details=sentiment_details,
        sentiment_aggregate=data.get("sentiment_aggregate"),
        self_consistency=self_consistency,
        confidence_modulation=confidence_modulation,
        models_loaded=data.get("models_loaded", []),
        timestamp=data.get("timestamp"),
    )
