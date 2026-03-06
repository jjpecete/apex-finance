"""Signal listing, detail, and lifecycle management endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.api.deps import get_db_session, get_event_bus
from src.api.events import Event, EventBus
from src.api.schemas.common import PaginationMeta
from src.api.schemas.signals import (
    AgentReasoningResponse,
    ComponentScoresResponse,
    ModifyRequest,
    RejectRequest,
    SignalActionResponse,
    SignalDetailResponse,
    SignalListResponse,
    SignalSummaryResponse,
)
from src.data.repository import (
    get_reasoning_for_signal,
    get_recent_signals,
    get_signal,
    get_signals_by_status,
    update_signal_status,
)

router = APIRouter(prefix="/api/signals", tags=["signals"])

# Valid state transitions
_VALID_TRANSITIONS = {
    "generated": {"approved", "rejected", "modified"},
    "presented": {"approved", "rejected", "modified"},
}


def _signal_to_summary(sig) -> SignalSummaryResponse:
    return SignalSummaryResponse(
        id=sig.id,
        created_at=sig.created_at,
        pair=sig.pair,
        direction=sig.direction,
        entry_price=str(sig.entry_price) if sig.entry_price else None,
        stop_loss=str(sig.stop_loss) if sig.stop_loss else None,
        take_profit=str(sig.take_profit) if sig.take_profit else None,
        confidence=str(sig.strength) if sig.strength else None,
        regime=sig.regime,
        status=sig.status,
    )


@router.get("", response_model=SignalListResponse)
async def list_signals(
    status: str | None = None,
    offset: int = 0,
    limit: int = 20,
    session: Session = Depends(get_db_session),
) -> SignalListResponse:
    """List signals with optional status filter."""
    if status:
        signals = get_signals_by_status(session, status, limit=limit)
    else:
        signals = get_recent_signals(session, limit=limit)

    data = [_signal_to_summary(s) for s in signals]
    return SignalListResponse(
        data=data,
        pagination=PaginationMeta(offset=offset, limit=limit, total=len(data)),
    )


@router.get("/{signal_id}", response_model=SignalDetailResponse)
async def get_signal_detail(
    signal_id: int,
    session: Session = Depends(get_db_session),
) -> SignalDetailResponse:
    """Get full signal detail with component scores and reasoning."""
    sig = get_signal(session, signal_id)
    if sig is None:
        raise HTTPException(status_code=404, detail=f"Signal {signal_id} not found")

    reasoning_rows = get_reasoning_for_signal(session, signal_id)
    reasoning = [
        AgentReasoningResponse(
            agent_name=r.agent_name,
            role=r.role,
            input_summary=r.input_summary,
            output=r.output,
            model_used=r.model_used,
            tokens_used=r.tokens_used,
            cost_usd=str(r.cost_usd) if r.cost_usd else None,
        )
        for r in reasoning_rows
    ]

    return SignalDetailResponse(
        id=sig.id,
        created_at=sig.created_at,
        pair=sig.pair,
        direction=sig.direction,
        entry_price=str(sig.entry_price) if sig.entry_price else None,
        stop_loss=str(sig.stop_loss) if sig.stop_loss else None,
        take_profit=str(sig.take_profit) if sig.take_profit else None,
        position_size=str(sig.position_size) if sig.position_size else None,
        confidence=str(sig.strength) if sig.strength else None,
        final_confidence=str(sig.final_confidence) if sig.final_confidence else None,
        technical_score=str(sig.technical_score) if sig.technical_score else None,
        macro_score=str(sig.macro_score) if sig.macro_score else None,
        cross_asset_score=str(sig.cross_asset_score) if sig.cross_asset_score else None,
        sentiment_score=str(sig.sentiment_score) if sig.sentiment_score else None,
        llm_conviction=str(sig.llm_conviction) if sig.llm_conviction else None,
        regime=sig.regime,
        status=sig.status,
        component_scores=ComponentScoresResponse(
            technical=str(sig.technical_score) if sig.technical_score else None,
            macro=str(sig.macro_score) if sig.macro_score else None,
            cross_asset=str(sig.cross_asset_score) if sig.cross_asset_score else None,
            sentiment=str(sig.sentiment_score) if sig.sentiment_score else None,
            llm_modulation=str(sig.llm_conviction) if sig.llm_conviction else None,
        ),
        reasoning=reasoning,
    )


def _validate_transition(current: str, target: str) -> None:
    """Validate signal state transition."""
    allowed = _VALID_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot transition from '{current}' to '{target}'",
        )


@router.post("/{signal_id}/approve", response_model=SignalActionResponse)
async def approve_signal(
    signal_id: int,
    session: Session = Depends(get_db_session),
    event_bus: EventBus = Depends(get_event_bus),
) -> SignalActionResponse:
    """Approve a signal."""
    sig = get_signal(session, signal_id)
    if sig is None:
        raise HTTPException(status_code=404, detail=f"Signal {signal_id} not found")
    _validate_transition(sig.status, "approved")
    update_signal_status(session, signal_id, "approved", user_action="approved")
    session.commit()
    await event_bus.publish(Event(
        event_type="signal.updated",
        payload={"id": signal_id, "status": "approved"},
    ))
    return SignalActionResponse(id=signal_id, status="approved", updated_at=datetime.now(UTC))


@router.post("/{signal_id}/reject", response_model=SignalActionResponse)
async def reject_signal(
    signal_id: int,
    body: RejectRequest,
    session: Session = Depends(get_db_session),
    event_bus: EventBus = Depends(get_event_bus),
) -> SignalActionResponse:
    """Reject a signal."""
    sig = get_signal(session, signal_id)
    if sig is None:
        raise HTTPException(status_code=404, detail=f"Signal {signal_id} not found")
    _validate_transition(sig.status, "rejected")
    update_signal_status(session, signal_id, "rejected", user_action="rejected", user_notes=body.reason)
    session.commit()
    await event_bus.publish(Event(
        event_type="signal.updated",
        payload={"id": signal_id, "status": "rejected"},
    ))
    return SignalActionResponse(id=signal_id, status="rejected", updated_at=datetime.now(UTC))


@router.post("/{signal_id}/modify", response_model=SignalActionResponse)
async def modify_signal(
    signal_id: int,
    body: ModifyRequest,
    session: Session = Depends(get_db_session),
    event_bus: EventBus = Depends(get_event_bus),
) -> SignalActionResponse:
    """Modify signal SL/TP."""
    sig = get_signal(session, signal_id)
    if sig is None:
        raise HTTPException(status_code=404, detail=f"Signal {signal_id} not found")
    _validate_transition(sig.status, "modified")

    from decimal import Decimal

    if body.stop_loss is not None:
        sig.stop_loss = Decimal(body.stop_loss)
    if body.take_profit is not None:
        sig.take_profit = Decimal(body.take_profit)
    sig.status = "modified"
    sig.user_action = "modified"
    session.commit()
    await event_bus.publish(Event(
        event_type="signal.updated",
        payload={"id": signal_id, "status": "modified"},
    ))
    return SignalActionResponse(id=signal_id, status="modified", updated_at=datetime.now(UTC))
