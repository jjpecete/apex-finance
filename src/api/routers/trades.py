"""Trade management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.deps import get_db_session
from src.api.schemas.common import PaginationMeta
from src.api.schemas.trades import (
    ReflectionResponse,
    TradeDetailResponse,
    TradeListResponse,
    TradeResponse,
)
from src.data.repository import get_reflection_for_trade, get_trade, get_trades

router = APIRouter(prefix="/api/trades", tags=["trades"])


def _trade_to_response(t) -> TradeResponse:
    return TradeResponse(
        id=t.id,
        signal_id=t.signal_id,
        pair=t.pair,
        direction=t.direction,
        entry_price=str(t.entry_price),
        exit_price=str(t.exit_price) if t.exit_price else None,
        stop_loss=str(t.stop_loss) if t.stop_loss else None,
        take_profit=str(t.take_profit) if t.take_profit else None,
        position_size=str(t.position_size) if t.position_size else None,
        pnl_pips=str(t.pnl_pips) if t.pnl_pips else None,
        pnl_usd=str(t.pnl_usd) if t.pnl_usd else None,
        status=t.status,
        entry_time=t.entry_time,
        exit_time=t.exit_time,
        exit_reason=t.exit_reason,
    )


@router.get("", response_model=TradeListResponse)
async def list_trades(
    status: str | None = None,
    offset: int = 0,
    limit: int = 20,
    session: Session = Depends(get_db_session),
) -> TradeListResponse:
    """List trades with optional status filter."""
    trades = get_trades(session, status=status, limit=limit)
    data = [_trade_to_response(t) for t in trades]
    return TradeListResponse(
        data=data,
        pagination=PaginationMeta(offset=offset, limit=limit, total=len(data)),
    )


@router.get("/{trade_id}", response_model=TradeDetailResponse)
async def get_trade_detail(
    trade_id: int,
    session: Session = Depends(get_db_session),
) -> TradeDetailResponse:
    """Get trade detail with optional reflection."""
    trade = get_trade(session, trade_id)
    if trade is None:
        raise HTTPException(status_code=404, detail=f"Trade {trade_id} not found")

    reflection = None
    if trade.status == "closed":
        ref = get_reflection_for_trade(session, trade_id)
        if ref:
            reflection = ReflectionResponse(
                reflection_text=ref.reflection_text,
                most_predictive=ref.most_predictive,
                least_predictive=ref.least_predictive,
                weights_before=ref.weights_before,
                weights_after=ref.weights_after,
                lesson_summary=ref.lesson_summary,
            )

    base = _trade_to_response(trade)
    return TradeDetailResponse(
        **base.model_dump(),
        reflection=reflection,
    )
