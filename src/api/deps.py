"""FastAPI dependency injection functions."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from sqlalchemy.orm import Session

    from src.api.events import EventBus
    from src.config.settings import Settings
    from src.pipeline.orchestrator import PipelineOrchestrator

_settings: Settings | None = None
_orchestrator: PipelineOrchestrator | None = None
_event_bus: EventBus | None = None


def set_settings(settings: Settings) -> None:
    """Set the global settings instance (called during lifespan)."""
    global _settings
    _settings = settings


def set_orchestrator(orchestrator: PipelineOrchestrator) -> None:
    """Set the global orchestrator instance (called during lifespan)."""
    global _orchestrator
    _orchestrator = orchestrator


def set_event_bus(event_bus: EventBus) -> None:
    """Set the global event bus instance (called during lifespan)."""
    global _event_bus
    _event_bus = event_bus


def get_settings() -> Settings:
    """Provide the Settings singleton."""
    if _settings is None:
        raise RuntimeError("Settings not initialized")
    return _settings


def get_orchestrator() -> PipelineOrchestrator:
    """Provide the PipelineOrchestrator singleton."""
    if _orchestrator is None:
        raise RuntimeError("Orchestrator not initialized")
    return _orchestrator


def get_event_bus() -> EventBus:
    """Provide the EventBus singleton."""
    if _event_bus is None:
        raise RuntimeError("EventBus not initialized")
    return _event_bus


async def get_db_session() -> AsyncGenerator[Session, None]:
    """Yield a SQLAlchemy session per request."""
    from src.data.repository import get_session

    with get_session() as session:
        yield session
