"""Strategy configuration and trust weights response schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class StrategyConfigResponse(BaseModel):
    """Single strategy configuration."""

    id: str
    name: str
    type: str
    parameters: dict
    regime_filter: list[str]


class StrategiesListResponse(BaseModel):
    """All strategy configurations."""

    strategies: list[StrategyConfigResponse]


class TrustWeightsResponse(BaseModel):
    """Current trust weight distribution."""

    weights: dict[str, str]
    adjustment_step: str
    last_updated: datetime | None = None
    source: str = "settings"
