"""Pipeline trigger and cycle report endpoints."""

from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import get_event_bus, get_orchestrator
from src.api.events import Event, EventBus
from src.api.schemas.pipeline import (
    PipelineCycleResponse,
    PipelinePortfolioSummary,
    PipelineSignalSummary,
    PipelineStageResponse,
    PipelineTriggerResponse,
)
from src.pipeline.orchestrator import PipelineOrchestrator

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])

_cycle_lock = asyncio.Lock()


@router.post("/trigger", response_model=PipelineTriggerResponse)
async def trigger_cycle(
    orchestrator: PipelineOrchestrator = Depends(get_orchestrator),
    event_bus: EventBus = Depends(get_event_bus),
) -> PipelineTriggerResponse:
    """Trigger a full analysis cycle on-demand."""
    if _cycle_lock.locked():
        raise HTTPException(
            status_code=409,
            detail="An analysis cycle is already running",
        )

    async with _cycle_lock:
        start = time.monotonic()

        # Run event injection + cycle
        orchestrator.check_and_inject_events()
        signals = orchestrator.run_cycle()
        orchestrator.persist_signals(signals)

        duration = round(time.monotonic() - start, 2)

        # Get portfolio status
        status = orchestrator.get_status()

        signal_summaries = []
        for sig in signals:
            d = orchestrator.signal_to_dict(sig)
            signal_summaries.append(PipelineSignalSummary(
                id=str(d.get("id", "")),
                direction=d.get("direction", ""),
                confidence=str(d.get("confidence", "")),
                status=d.get("status", ""),
            ))

        # Publish events
        await event_bus.publish(Event(
            event_type="cycle.completed",
            payload={"signals_generated": len(signals), "duration_seconds": duration},
        ))
        for sig_summary in signal_summaries:
            await event_bus.publish(Event(
                event_type="signal.new",
                payload=sig_summary.model_dump(),
            ))

        # Determine regime from first signal or default
        regime = None
        if signals:
            regime = getattr(signals[0], "regime", None)

        return PipelineTriggerResponse(
            status="completed",
            signals_generated=len(signals),
            signals=signal_summaries,
            regime=regime,
            portfolio=PipelinePortfolioSummary(
                balance=str(status["balance"]),
                nav=str(status["nav"]),
            ),
            duration_seconds=duration,
        )


@router.get("/last-cycle", response_model=PipelineCycleResponse)
async def get_last_cycle(
    orchestrator: PipelineOrchestrator = Depends(get_orchestrator),
) -> PipelineCycleResponse:
    """Return the last completed pipeline cycle report."""
    data = orchestrator.last_cycle_report
    if data is None:
        return PipelineCycleResponse()

    stages = [
        PipelineStageResponse(
            name=s.get("name", ""),
            status=s.get("status", ""),
            duration_ms=s.get("duration_ms", 0.0),
            outputs=s.get("outputs", {}),
            filter_reason=s.get("filter_reason"),
        )
        for s in data.get("stages", [])
    ]

    return PipelineCycleResponse(
        timestamp=data.get("timestamp"),
        duration_seconds=data.get("duration_seconds"),
        signals_generated=data.get("signals_generated", 0),
        stages=stages,
    )
