"""
APEX Trading Platform - SQLAlchemy 2.x ORM Models

All 17 domain models for the APEX forex trading platform covering
market data, macro indicators, sentiment, signals, trades, and reflections.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    """Declarative base for all APEX models."""
    pass


# ---------------------------------------------------------------------------
# 1. OHLCV
# ---------------------------------------------------------------------------

class OHLCV(Base):
    __tablename__ = "ohlcv"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pair: Mapped[str] = mapped_column(String(10), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(5), nullable=False)
    open: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    tick_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="oanda")

    __table_args__ = (
        UniqueConstraint("timestamp", "pair", "timeframe", "source", name="uq_ohlcv_ts_pair_tf_src"),
        Index("idx_ohlcv_pair_tf_time", "pair", "timeframe", timestamp.desc()),
    )

    def __repr__(self) -> str:
        return (
            f"<OHLCV(id={self.id}, pair={self.pair!r}, timeframe={self.timeframe!r}, "
            f"timestamp={self.timestamp}, close={self.close})>"
        )


# ---------------------------------------------------------------------------
# 2. TechnicalIndicator
# ---------------------------------------------------------------------------

class TechnicalIndicator(Base):
    __tablename__ = "technical_indicators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pair: Mapped[str] = mapped_column(String(10), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(5), nullable=False)
    rsi_14: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    macd_line: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    macd_signal: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    macd_histogram: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    ema_50: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    ema_200: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    bb_upper: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    bb_middle: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    bb_lower: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    bb_width: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    atr_14: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    adx_14: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    stoch_k: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    stoch_d: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)

    __table_args__ = (
        UniqueConstraint("timestamp", "pair", "timeframe", name="uq_tech_ind_ts_pair_tf"),
    )

    def __repr__(self) -> str:
        return (
            f"<TechnicalIndicator(id={self.id}, pair={self.pair!r}, "
            f"timeframe={self.timeframe!r}, timestamp={self.timestamp})>"
        )


# ---------------------------------------------------------------------------
# 3. MacroIndicator
# ---------------------------------------------------------------------------

class MacroIndicator(Base):
    __tablename__ = "macro_indicators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    indicator_name: Mapped[str] = mapped_column(String(50), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(15, 6), nullable=False)
    country: Mapped[str] = mapped_column(String(5), nullable=False)
    series_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False)

    __table_args__ = (
        UniqueConstraint("date", "indicator_name", "source", name="uq_macro_date_name_src"),
    )

    def __repr__(self) -> str:
        return (
            f"<MacroIndicator(id={self.id}, indicator_name={self.indicator_name!r}, "
            f"date={self.date}, country={self.country!r})>"
        )


# ---------------------------------------------------------------------------
# 4. EconomicEvent
# ---------------------------------------------------------------------------

class EconomicEvent(Base):
    __tablename__ = "economic_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    country: Mapped[str] = mapped_column(String(5), nullable=False)
    event_name: Mapped[str] = mapped_column(String(200), nullable=False)
    impact: Mapped[str] = mapped_column(String(10), nullable=False)
    actual: Mapped[Decimal | None] = mapped_column(Numeric(15, 4), nullable=True)
    forecast: Mapped[Decimal | None] = mapped_column(Numeric(15, 4), nullable=True)
    previous: Mapped[Decimal | None] = mapped_column(Numeric(15, 4), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="finnhub")

    __table_args__ = (
        UniqueConstraint("event_time", "event_name", "country", name="uq_econ_event_time_name_country"),
    )

    def __repr__(self) -> str:
        return (
            f"<EconomicEvent(id={self.id}, event_name={self.event_name!r}, "
            f"event_time={self.event_time}, impact={self.impact!r})>"
        )


# ---------------------------------------------------------------------------
# 5. COTReport
# ---------------------------------------------------------------------------

class COTReport(Base):
    __tablename__ = "cot_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_date: Mapped[date] = mapped_column(Date, nullable=False)
    data_date: Mapped[date] = mapped_column(Date, nullable=False)
    instrument: Mapped[str] = mapped_column(String(20), nullable=False)
    noncomm_long: Mapped[int | None] = mapped_column(Integer, nullable=True)
    noncomm_short: Mapped[int | None] = mapped_column(Integer, nullable=True)
    noncomm_spread: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comm_long: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comm_short: Mapped[int | None] = mapped_column(Integer, nullable=True)
    open_interest: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lev_money_long: Mapped[int | None] = mapped_column(Integer, nullable=True)
    lev_money_short: Mapped[int | None] = mapped_column(Integer, nullable=True)
    asset_mgr_long: Mapped[int | None] = mapped_column(Integer, nullable=True)
    asset_mgr_short: Mapped[int | None] = mapped_column(Integer, nullable=True)
    net_speculative: Mapped[int | None] = mapped_column(Integer, nullable=True)
    net_spec_pct_52w: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="cftc")

    __table_args__ = (
        UniqueConstraint("report_date", "instrument", name="uq_cot_report_date_instrument"),
    )

    def __repr__(self) -> str:
        return (
            f"<COTReport(id={self.id}, instrument={self.instrument!r}, "
            f"report_date={self.report_date}, net_speculative={self.net_speculative})>"
        )


# ---------------------------------------------------------------------------
# 6. RetailSentiment
# ---------------------------------------------------------------------------

class RetailSentiment(Base):
    __tablename__ = "retail_sentiment"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pair: Mapped[str] = mapped_column(String(10), nullable=False)
    long_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    short_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    total_positions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False)

    __table_args__ = (
        UniqueConstraint("timestamp", "pair", "source", name="uq_retail_sent_ts_pair_src"),
    )

    def __repr__(self) -> str:
        return (
            f"<RetailSentiment(id={self.id}, pair={self.pair!r}, "
            f"timestamp={self.timestamp}, long_pct={self.long_pct})>"
        )


# ---------------------------------------------------------------------------
# 7. NewsArticle
# ---------------------------------------------------------------------------

class NewsArticle(Base):
    __tablename__ = "news_articles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    headline: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    sentiment_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    sentiment_label: Mapped[str | None] = mapped_column(String(20), nullable=True)
    relevance_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    source_api: Mapped[str] = mapped_column(String(20), nullable=False)

    __table_args__ = (
        UniqueConstraint("published_at", "headline", name="uq_news_published_headline"),
    )

    def __repr__(self) -> str:
        return (
            f"<NewsArticle(id={self.id}, headline={self.headline[:60]!r}..., "
            f"published_at={self.published_at})>"
        )


# ---------------------------------------------------------------------------
# 8. CrossAssetPrice
# ---------------------------------------------------------------------------

class CrossAssetPrice(Base):
    __tablename__ = "cross_asset_prices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    asset: Mapped[str] = mapped_column(String(20), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(15, 6), nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False)

    __table_args__ = (
        UniqueConstraint("date", "asset", "source", name="uq_cross_asset_date_asset_src"),
    )

    def __repr__(self) -> str:
        return (
            f"<CrossAssetPrice(id={self.id}, asset={self.asset!r}, "
            f"date={self.date}, value={self.value})>"
        )


# ---------------------------------------------------------------------------
# 9. CMEFutures
# ---------------------------------------------------------------------------

class CMEFutures(Base):
    __tablename__ = "cme_futures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    contract: Mapped[str] = mapped_column(String(20), nullable=False)
    open: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    high: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    low: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    settle: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    open_interest: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="nasdaq_data_link")

    __table_args__ = (
        UniqueConstraint("date", "contract", name="uq_cme_date_contract"),
    )

    def __repr__(self) -> str:
        return (
            f"<CMEFutures(id={self.id}, contract={self.contract!r}, "
            f"date={self.date}, settle={self.settle})>"
        )


# ---------------------------------------------------------------------------
# 10. RegimeState
# ---------------------------------------------------------------------------

class RegimeState(Base):
    __tablename__ = "regime_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pair: Mapped[str] = mapped_column(String(10), nullable=False)
    regime: Mapped[str] = mapped_column(String(15), nullable=False)
    adx_value: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    di_plus: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    di_minus: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    bb_width_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    primary_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    hmm_state: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hmm_probability: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    detectors_agree: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    atr_ratio: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)

    __table_args__ = (
        UniqueConstraint("timestamp", "pair", name="uq_regime_ts_pair"),
    )

    def __repr__(self) -> str:
        return (
            f"<RegimeState(id={self.id}, pair={self.pair!r}, "
            f"regime={self.regime!r}, timestamp={self.timestamp})>"
        )


# ---------------------------------------------------------------------------
# 11. VarianceRiskPremium
# ---------------------------------------------------------------------------

class VarianceRiskPremium(Base):
    __tablename__ = "variance_risk_premium"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    pair: Mapped[str] = mapped_column(String(10), nullable=False, default="EUR_USD")
    implied_vol_1m: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    realized_vol_1m: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    vrp: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    vrp_zscore: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="cme_nasdaq")

    __table_args__ = (
        UniqueConstraint("date", "pair", name="uq_vrp_date_pair"),
    )

    def __repr__(self) -> str:
        return (
            f"<VarianceRiskPremium(id={self.id}, pair={self.pair!r}, "
            f"date={self.date}, vrp={self.vrp})>"
        )


# ---------------------------------------------------------------------------
# 12. MonthEndFlow
# ---------------------------------------------------------------------------

class MonthEndFlow(Base):
    __tablename__ = "month_end_flows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    sp500_return_mtd: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    stoxx600_return_mtd: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    performance_diff: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    flow_signal: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    business_days_to_month_end: Mapped[int | None] = mapped_column(Integer, nullable=True)

    __table_args__ = (
        UniqueConstraint("date", name="uq_month_end_flow_date"),
    )

    def __repr__(self) -> str:
        return (
            f"<MonthEndFlow(id={self.id}, date={self.date}, "
            f"flow_signal={self.flow_signal})>"
        )


# ---------------------------------------------------------------------------
# 13. EMFXStress
# ---------------------------------------------------------------------------

class EMFXStress(Base):
    __tablename__ = "em_fx_stress"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    usd_mxn_change_1d: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    usd_zar_change_1d: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    usd_try_change_1d: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    composite_zscore: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    stress_flag: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    __table_args__ = (
        UniqueConstraint("timestamp", name="uq_emfx_stress_ts"),
    )

    def __repr__(self) -> str:
        return (
            f"<EMFXStress(id={self.id}, timestamp={self.timestamp}, "
            f"composite_zscore={self.composite_zscore}, stress_flag={self.stress_flag})>"
        )


# ---------------------------------------------------------------------------
# 14. Signal
# ---------------------------------------------------------------------------

class Signal(Base):
    __tablename__ = "signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    pair: Mapped[str] = mapped_column(String(10), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    strength: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    regime: Mapped[str] = mapped_column(String(15), nullable=False)
    entry_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    stop_loss: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    take_profit: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    atr: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    position_size: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    technical_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    macro_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    cross_asset_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    sentiment_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    llm_conviction: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    final_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    llm_direction: Mapped[str | None] = mapped_column(String(10), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    user_action: Mapped[str | None] = mapped_column(String(20), nullable=True)
    user_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    agent_reasonings: Mapped[list["AgentReasoning"]] = relationship(
        "AgentReasoning", back_populates="signal", cascade="all, delete-orphan"
    )
    trades: Mapped[list["Trade"]] = relationship(
        "Trade", back_populates="signal", cascade="all, delete-orphan"
    )
    reflections: Mapped[list["Reflection"]] = relationship(
        "Reflection", back_populates="signal", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_signals_status", "status"),
        Index("idx_signals_pair_created", "pair", "created_at"),
    )

    def __repr__(self) -> str:
        return (
            f"<Signal(id={self.id}, pair={self.pair!r}, direction={self.direction!r}, "
            f"strength={self.strength}, status={self.status!r})>"
        )


# ---------------------------------------------------------------------------
# 15. AgentReasoning
# ---------------------------------------------------------------------------

class AgentReasoning(Base):
    __tablename__ = "agent_reasoning"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    signal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("signals.id"), nullable=False
    )
    agent_name: Mapped[str] = mapped_column(String(50), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False)
    input_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    output: Mapped[str] = mapped_column(Text, nullable=False)
    model_used: Mapped[str | None] = mapped_column(String(50), nullable=True)
    tokens_used: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(8, 6), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    memories_used: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    signal: Mapped["Signal"] = relationship("Signal", back_populates="agent_reasonings")

    __table_args__ = (
        Index("idx_agent_reasoning_signal", "signal_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<AgentReasoning(id={self.id}, signal_id={self.signal_id}, "
            f"agent_name={self.agent_name!r}, role={self.role!r})>"
        )


# ---------------------------------------------------------------------------
# 16. Trade
# ---------------------------------------------------------------------------

class Trade(Base):
    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    signal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("signals.id"), nullable=False
    )
    oanda_trade_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    pair: Mapped[str] = mapped_column(String(10), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)
    entry_price: Mapped[Decimal] = mapped_column(Numeric(10, 5), nullable=False)
    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exit_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    exit_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    stop_loss: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    take_profit: Mapped[Decimal | None] = mapped_column(Numeric(10, 5), nullable=True)
    position_size: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    pnl_pips: Mapped[Decimal | None] = mapped_column(Numeric(10, 1), nullable=True)
    pnl_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    signal: Mapped["Signal"] = relationship("Signal", back_populates="trades")
    reflections: Mapped[list["Reflection"]] = relationship(
        "Reflection", back_populates="trade", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_trades_signal", "signal_id"),
        Index("idx_trades_status", "status"),
        Index("idx_trades_pair_time", "pair", "entry_time"),
    )

    def __repr__(self) -> str:
        return (
            f"<Trade(id={self.id}, pair={self.pair!r}, direction={self.direction!r}, "
            f"entry_price={self.entry_price}, status={self.status!r})>"
        )


# ---------------------------------------------------------------------------
# 17. Reflection
# ---------------------------------------------------------------------------

class Reflection(Base):
    __tablename__ = "reflections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trade_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("trades.id"), nullable=False
    )
    signal_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("signals.id"), nullable=False
    )
    reflection_text: Mapped[str] = mapped_column(Text, nullable=False)
    most_predictive: Mapped[str | None] = mapped_column(String(50), nullable=True)
    least_predictive: Mapped[str | None] = mapped_column(String(50), nullable=True)
    lesson_summary: Mapped[str] = mapped_column(Text, nullable=False)
    weights_before: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    weights_after: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    model_used: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Relationships
    trade: Mapped["Trade"] = relationship("Trade", back_populates="reflections")
    signal: Mapped["Signal"] = relationship("Signal", back_populates="reflections")

    __table_args__ = (
        Index("idx_reflections_trade", "trade_id"),
        Index("idx_reflections_signal", "signal_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<Reflection(id={self.id}, trade_id={self.trade_id}, "
            f"signal_id={self.signal_id})>"
        )
