"""Portfolio status endpoint."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends

from src.api.deps import get_orchestrator
from src.api.schemas.portfolio import PortfolioStatusResponse
from src.pipeline.orchestrator import PipelineOrchestrator

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


@router.get("/status", response_model=PortfolioStatusResponse)
async def get_portfolio_status(
    orchestrator: PipelineOrchestrator = Depends(get_orchestrator),
) -> PortfolioStatusResponse:
    """Return current portfolio snapshot."""
    status = orchestrator.get_status()
    return PortfolioStatusResponse(
        balance=str(status["balance"]),
        nav=str(status["nav"]),
        unrealized_pl=str(status["unrealized_pl"]),
        drawdown_pct=str(status["drawdown_pct"]),
        max_drawdown_pct=str(status["max_drawdown_pct"]),
        open_trade_count=status["open_trade_count"],
        cppi_multiplier=str(status["cppi_multiplier"]),
        aggregate_risk_pct=str(status["aggregate_risk_pct"]),
        updated_at=datetime.now(UTC),
    )
