"""Strategy configuration and trust weights endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends

from src.api.deps import get_orchestrator, get_settings
from src.api.schemas.config import (
    StrategiesListResponse,
    StrategyConfigResponse,
    TrustWeightsResponse,
)
from src.config.settings import Settings
from src.pipeline.orchestrator import PipelineOrchestrator

router = APIRouter(prefix="/api/config", tags=["config"])


@router.get("/strategies", response_model=StrategiesListResponse)
async def get_strategies(
    settings: Settings = Depends(get_settings),
) -> StrategiesListResponse:
    """Return all strategy configurations."""
    strategies = [
        StrategyConfigResponse(
            id="A",
            name="Trend Following",
            type="trend_following",
            parameters=settings.strategy_a.model_dump(),
            regime_filter=["trending"],
        ),
        StrategyConfigResponse(
            id="B",
            name="Mean Reversion",
            type="mean_reversion",
            parameters=settings.strategy_b.model_dump(),
            regime_filter=["ranging"],
        ),
        StrategyConfigResponse(
            id="C",
            name="Event Driven",
            type="event_driven",
            parameters=settings.strategy_c.model_dump(),
            regime_filter=["trending", "volatile"],
        ),
    ]
    return StrategiesListResponse(strategies=strategies)


@router.get("/trust-weights", response_model=TrustWeightsResponse)
async def get_trust_weights(
    orchestrator: PipelineOrchestrator = Depends(get_orchestrator),
    settings: Settings = Depends(get_settings),
) -> TrustWeightsResponse:
    """Return current trust weight distribution."""
    weights = {
        "technical": str(settings.trust_weights.technical),
        "macro": str(settings.trust_weights.macro),
        "cross_asset": str(settings.trust_weights.cross_asset),
        "sentiment": str(settings.trust_weights.sentiment),
    }

    # Try to get live weights from generator
    if hasattr(orchestrator, "_generator") and hasattr(orchestrator._generator, "_trust_weights"):
        tw = orchestrator._generator._trust_weights
        weights = {k: str(v) for k, v in tw.items()}

    source = "reflection_engine" if orchestrator._reflection else "settings"

    return TrustWeightsResponse(
        weights=weights,
        adjustment_step=str(settings.trust_weights.adjustment_step),
        last_updated=datetime.now(UTC),
        source=source,
    )
