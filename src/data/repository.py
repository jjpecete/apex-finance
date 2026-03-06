"""Database access layer with session-per-cycle pattern."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import create_engine, desc, select
from sqlalchemy.orm import Session, sessionmaker

from src.data.models import (
    OHLCV,
    AgentReasoning,
    Base,
    COTReport,
    CrossAssetPrice,
    EconomicEvent,
    EMFXStress,
    MacroIndicator,
    MonthEndFlow,
    Reflection,
    RegimeState,
    RetailSentiment,
    Signal,
    Trade,
    VarianceRiskPremium,
)

if TYPE_CHECKING:
    from collections.abc import Generator

_engine: Any = None
_session_factory: sessionmaker[Session] | None = None


def init_db(database_url: str) -> None:
    """Initialize database engine and session factory."""
    global _engine, _session_factory
    _engine = create_engine(database_url, echo=False, pool_pre_ping=True)
    _session_factory = sessionmaker(bind=_engine, expire_on_commit=False)


def create_tables() -> None:
    """Create all tables (for testing only - use Alembic in production)."""
    if _engine is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    Base.metadata.create_all(_engine)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Provide a transactional session scope (session-per-cycle)."""
    if _session_factory is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    session = _session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# --- OHLCV ---


def get_candles(
    session: Session,
    pair: str,
    timeframe: str,
    count: int = 500,
) -> list[OHLCV]:
    """Fetch the most recent N candles for a pair/timeframe."""
    stmt = (
        select(OHLCV)
        .where(OHLCV.pair == pair, OHLCV.timeframe == timeframe)
        .order_by(desc(OHLCV.timestamp))
        .limit(count)
    )
    return list(session.scalars(stmt).all())


def upsert_candles(session: Session, candles: list[OHLCV]) -> int:
    """Insert candles, skipping duplicates. Returns count of new candles."""
    count = 0
    for candle in candles:
        existing = session.scalars(
            select(OHLCV).where(
                OHLCV.timestamp == candle.timestamp,
                OHLCV.pair == candle.pair,
                OHLCV.timeframe == candle.timeframe,
                OHLCV.source == candle.source,
            )
        ).first()
        if existing is None:
            session.add(candle)
            count += 1
    return count


# --- Macro ---


def get_latest_macro(
    session: Session, indicator_name: str, country: str = "US"
) -> MacroIndicator | None:
    """Get the most recent value for a macro indicator."""
    stmt = (
        select(MacroIndicator)
        .where(
            MacroIndicator.indicator_name == indicator_name,
            MacroIndicator.country == country,
        )
        .order_by(desc(MacroIndicator.date))
        .limit(1)
    )
    return session.scalars(stmt).first()


def save_macro(session: Session, indicator: MacroIndicator) -> None:
    """Save a macro indicator value."""
    session.add(indicator)


# --- Economic Events ---


def get_upcoming_events(
    session: Session,
    impact: str = "high",
    hours_ahead: int = 24,
) -> list[EconomicEvent]:
    """Get upcoming high-impact economic events."""
    now = datetime.utcnow()
    stmt = (
        select(EconomicEvent)
        .where(
            EconomicEvent.impact == impact,
            EconomicEvent.event_time >= now,
        )
        .order_by(EconomicEvent.event_time)
    )
    return list(session.scalars(stmt).all())


# --- COT ---


def get_latest_cot(session: Session, instrument: str = "EURO_FX") -> COTReport | None:
    """Get most recent COT report."""
    stmt = (
        select(COTReport)
        .where(COTReport.instrument == instrument)
        .order_by(desc(COTReport.report_date))
        .limit(1)
    )
    return session.scalars(stmt).first()


# --- Retail Sentiment ---


def get_latest_sentiment(
    session: Session, pair: str = "EUR_USD"
) -> RetailSentiment | None:
    """Get most recent retail sentiment snapshot."""
    stmt = (
        select(RetailSentiment)
        .where(RetailSentiment.pair == pair)
        .order_by(desc(RetailSentiment.timestamp))
        .limit(1)
    )
    return session.scalars(stmt).first()


# --- Regime ---


def get_latest_regime(session: Session, pair: str = "EUR_USD") -> RegimeState | None:
    """Get most recent regime classification."""
    stmt = (
        select(RegimeState)
        .where(RegimeState.pair == pair)
        .order_by(desc(RegimeState.timestamp))
        .limit(1)
    )
    return session.scalars(stmt).first()


def save_regime(session: Session, regime: RegimeState) -> None:
    """Save a regime state assessment."""
    session.add(regime)


# --- Signals ---


def save_signal(session: Session, signal: Signal) -> Signal:
    """Persist a signal to the database."""
    session.add(signal)
    session.flush()
    return signal


def get_signal(session: Session, signal_id: int) -> Signal | None:
    """Get a signal by ID."""
    return session.get(Signal, signal_id)


def get_signals_by_status(
    session: Session, status: str, limit: int = 20
) -> list[Signal]:
    """Get signals filtered by status."""
    stmt = (
        select(Signal)
        .where(Signal.status == status)
        .order_by(desc(Signal.created_at))
        .limit(limit)
    )
    return list(session.scalars(stmt).all())


def get_recent_signals(session: Session, limit: int = 20) -> list[Signal]:
    """Get the most recent signals."""
    stmt = select(Signal).order_by(desc(Signal.created_at)).limit(limit)
    return list(session.scalars(stmt).all())


def update_signal_status(
    session: Session,
    signal_id: int,
    status: str,
    user_action: str | None = None,
    user_notes: str | None = None,
) -> Signal | None:
    """Update signal status and user action."""
    signal = session.get(Signal, signal_id)
    if signal is not None:
        signal.status = status
        if user_action is not None:
            signal.user_action = user_action
        if user_notes is not None:
            signal.user_notes = user_notes
    return signal


# --- Trades ---


def save_trade(session: Session, trade: Trade) -> Trade:
    """Persist a trade record."""
    session.add(trade)
    session.flush()
    return trade


def get_trade(session: Session, trade_id: int) -> Trade | None:
    """Get a trade by ID."""
    return session.get(Trade, trade_id)


def get_open_trades(session: Session, pair: str | None = None) -> list[Trade]:
    """Get all open trades, optionally filtered by pair."""
    stmt = select(Trade).where(Trade.status == "open")
    if pair is not None:
        stmt = stmt.where(Trade.pair == pair)
    stmt = stmt.order_by(desc(Trade.entry_time))
    return list(session.scalars(stmt).all())


def get_trades(
    session: Session,
    status: str | None = None,
    limit: int = 20,
) -> list[Trade]:
    """Get trades with optional status filter."""
    stmt = select(Trade)
    if status is not None:
        stmt = stmt.where(Trade.status == status)
    stmt = stmt.order_by(desc(Trade.entry_time)).limit(limit)
    return list(session.scalars(stmt).all())


# --- Agent Reasoning ---


def save_reasoning(session: Session, reasoning: AgentReasoning) -> None:
    """Save an agent reasoning entry."""
    session.add(reasoning)


def get_reasoning_for_signal(
    session: Session, signal_id: int
) -> list[AgentReasoning]:
    """Get all agent reasoning entries for a signal."""
    stmt = (
        select(AgentReasoning)
        .where(AgentReasoning.signal_id == signal_id)
        .order_by(AgentReasoning.created_at)
    )
    return list(session.scalars(stmt).all())


# --- Reflections ---


def save_reflection(session: Session, reflection: Reflection) -> None:
    """Save a post-trade reflection."""
    session.add(reflection)


def get_reflection_for_trade(
    session: Session, trade_id: int
) -> Reflection | None:
    """Get the reflection for a specific trade."""
    stmt = select(Reflection).where(Reflection.trade_id == trade_id)
    return session.scalars(stmt).first()


# --- Cross-Asset ---


def get_cross_asset_prices(
    session: Session,
    asset: str,
    days: int = 252,
) -> list[CrossAssetPrice]:
    """Get recent cross-asset price history."""
    stmt = (
        select(CrossAssetPrice)
        .where(CrossAssetPrice.asset == asset)
        .order_by(desc(CrossAssetPrice.date))
        .limit(days)
    )
    return list(session.scalars(stmt).all())


# --- VRP ---


def get_latest_vrp(session: Session, pair: str = "EUR_USD") -> VarianceRiskPremium | None:
    """Get most recent VRP calculation."""
    stmt = (
        select(VarianceRiskPremium)
        .where(VarianceRiskPremium.pair == pair)
        .order_by(desc(VarianceRiskPremium.date))
        .limit(1)
    )
    return session.scalars(stmt).first()


# --- Month-End Flows ---


def get_latest_month_end_flow(session: Session) -> MonthEndFlow | None:
    """Get most recent month-end flow signal."""
    stmt = select(MonthEndFlow).order_by(desc(MonthEndFlow.date)).limit(1)
    return session.scalars(stmt).first()


# --- EM FX Stress ---


def get_latest_em_stress(session: Session) -> EMFXStress | None:
    """Get most recent EM FX stress assessment."""
    stmt = select(EMFXStress).order_by(desc(EMFXStress.timestamp)).limit(1)
    return session.scalars(stmt).first()
