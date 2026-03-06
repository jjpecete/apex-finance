"""Portfolio status response schema."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class PortfolioStatusResponse(BaseModel):
    """Portfolio snapshot returned by GET /api/portfolio/status."""

    balance: str
    nav: str
    unrealized_pl: str
    drawdown_pct: str
    max_drawdown_pct: str
    open_trade_count: int
    cppi_multiplier: str
    aggregate_risk_pct: str
    updated_at: datetime
