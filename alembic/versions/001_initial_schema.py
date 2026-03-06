"""Initial schema -- all 17 APEX domain tables.

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-03-04

Creates:
    1.  ohlcv
    2.  technical_indicators
    3.  macro_indicators
    4.  economic_events
    5.  cot_reports
    6.  retail_sentiment
    7.  news_articles
    8.  cross_asset_prices
    9.  cme_futures
    10. regime_states
    11. variance_risk_premium
    12. month_end_flows
    13. em_fx_stress
    14. signals
    15. agent_reasoning
    16. trades
    17. reflections
"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. ohlcv
    # ------------------------------------------------------------------
    op.create_table(
        "ohlcv",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pair", sa.String(10), nullable=False),
        sa.Column("timeframe", sa.String(5), nullable=False),
        sa.Column("open", sa.Numeric(10, 5), nullable=False),
        sa.Column("high", sa.Numeric(10, 5), nullable=False),
        sa.Column("low", sa.Numeric(10, 5), nullable=False),
        sa.Column("close", sa.Numeric(10, 5), nullable=False),
        sa.Column("tick_volume", sa.Integer, nullable=True),
        sa.Column("source", sa.String(20), nullable=False, server_default="oanda"),
        sa.UniqueConstraint(
            "timestamp", "pair", "timeframe", "source",
            name="uq_ohlcv_ts_pair_tf_src",
        ),
    )
    op.create_index(
        "idx_ohlcv_pair_tf_time",
        "ohlcv",
        ["pair", "timeframe", sa.text("timestamp DESC")],
    )

    # ------------------------------------------------------------------
    # 2. technical_indicators
    # ------------------------------------------------------------------
    op.create_table(
        "technical_indicators",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pair", sa.String(10), nullable=False),
        sa.Column("timeframe", sa.String(5), nullable=False),
        sa.Column("rsi_14", sa.Numeric(8, 4), nullable=False),
        sa.Column("macd_line", sa.Numeric(12, 6), nullable=False),
        sa.Column("macd_signal", sa.Numeric(12, 6), nullable=False),
        sa.Column("macd_histogram", sa.Numeric(12, 6), nullable=False),
        sa.Column("ema_50", sa.Numeric(10, 5), nullable=False),
        sa.Column("ema_200", sa.Numeric(10, 5), nullable=False),
        sa.Column("bb_upper", sa.Numeric(10, 5), nullable=False),
        sa.Column("bb_middle", sa.Numeric(10, 5), nullable=False),
        sa.Column("bb_lower", sa.Numeric(10, 5), nullable=False),
        sa.Column("bb_width", sa.Numeric(10, 6), nullable=False),
        sa.Column("atr_14", sa.Numeric(10, 5), nullable=False),
        sa.Column("adx_14", sa.Numeric(8, 4), nullable=False),
        sa.Column("stoch_k", sa.Numeric(8, 4), nullable=False),
        sa.Column("stoch_d", sa.Numeric(8, 4), nullable=False),
        sa.UniqueConstraint(
            "timestamp", "pair", "timeframe",
            name="uq_tech_ind_ts_pair_tf",
        ),
    )

    # ------------------------------------------------------------------
    # 3. macro_indicators
    # ------------------------------------------------------------------
    op.create_table(
        "macro_indicators",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("indicator_name", sa.String(50), nullable=False),
        sa.Column("value", sa.Numeric(15, 6), nullable=False),
        sa.Column("country", sa.String(5), nullable=False),
        sa.Column("series_id", sa.String(100), nullable=True),
        sa.Column("source", sa.String(20), nullable=False),
        sa.UniqueConstraint(
            "date", "indicator_name", "source",
            name="uq_macro_date_name_src",
        ),
    )

    # ------------------------------------------------------------------
    # 4. economic_events
    # ------------------------------------------------------------------
    op.create_table(
        "economic_events",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("event_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("country", sa.String(5), nullable=False),
        sa.Column("event_name", sa.String(200), nullable=False),
        sa.Column("impact", sa.String(10), nullable=False),
        sa.Column("actual", sa.Numeric(15, 4), nullable=True),
        sa.Column("forecast", sa.Numeric(15, 4), nullable=True),
        sa.Column("previous", sa.Numeric(15, 4), nullable=True),
        sa.Column("unit", sa.String(20), nullable=True),
        sa.Column("source", sa.String(20), nullable=False, server_default="finnhub"),
        sa.UniqueConstraint(
            "event_time", "event_name", "country",
            name="uq_econ_event_time_name_country",
        ),
    )

    # ------------------------------------------------------------------
    # 5. cot_reports
    # ------------------------------------------------------------------
    op.create_table(
        "cot_reports",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("report_date", sa.Date, nullable=False),
        sa.Column("data_date", sa.Date, nullable=False),
        sa.Column("instrument", sa.String(20), nullable=False),
        sa.Column("noncomm_long", sa.Integer, nullable=True),
        sa.Column("noncomm_short", sa.Integer, nullable=True),
        sa.Column("noncomm_spread", sa.Integer, nullable=True),
        sa.Column("comm_long", sa.Integer, nullable=True),
        sa.Column("comm_short", sa.Integer, nullable=True),
        sa.Column("open_interest", sa.Integer, nullable=True),
        sa.Column("lev_money_long", sa.Integer, nullable=True),
        sa.Column("lev_money_short", sa.Integer, nullable=True),
        sa.Column("asset_mgr_long", sa.Integer, nullable=True),
        sa.Column("asset_mgr_short", sa.Integer, nullable=True),
        sa.Column("net_speculative", sa.Integer, nullable=True),
        sa.Column("net_spec_pct_52w", sa.Numeric(5, 2), nullable=True),
        sa.Column("source", sa.String(20), nullable=False, server_default="cftc"),
        sa.UniqueConstraint(
            "report_date", "instrument",
            name="uq_cot_report_date_instrument",
        ),
    )

    # ------------------------------------------------------------------
    # 6. retail_sentiment
    # ------------------------------------------------------------------
    op.create_table(
        "retail_sentiment",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pair", sa.String(10), nullable=False),
        sa.Column("long_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("short_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("total_positions", sa.Integer, nullable=True),
        sa.Column("source", sa.String(20), nullable=False),
        sa.UniqueConstraint(
            "timestamp", "pair", "source",
            name="uq_retail_sent_ts_pair_src",
        ),
    )

    # ------------------------------------------------------------------
    # 7. news_articles
    # ------------------------------------------------------------------
    op.create_table(
        "news_articles",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("headline", sa.Text, nullable=False),
        sa.Column("summary", sa.Text, nullable=True),
        sa.Column("source_name", sa.String(50), nullable=True),
        sa.Column("source_url", sa.Text, nullable=True),
        sa.Column("sentiment_score", sa.Numeric(5, 4), nullable=True),
        sa.Column("sentiment_label", sa.String(20), nullable=True),
        sa.Column("relevance_score", sa.Numeric(5, 4), nullable=True),
        sa.Column("source_api", sa.String(20), nullable=False),
        sa.UniqueConstraint(
            "published_at", "headline",
            name="uq_news_published_headline",
        ),
    )

    # ------------------------------------------------------------------
    # 8. cross_asset_prices
    # ------------------------------------------------------------------
    op.create_table(
        "cross_asset_prices",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("asset", sa.String(20), nullable=False),
        sa.Column("value", sa.Numeric(15, 6), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.UniqueConstraint(
            "date", "asset", "source",
            name="uq_cross_asset_date_asset_src",
        ),
    )

    # ------------------------------------------------------------------
    # 9. cme_futures
    # ------------------------------------------------------------------
    op.create_table(
        "cme_futures",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("contract", sa.String(20), nullable=False),
        sa.Column("open", sa.Numeric(10, 5), nullable=True),
        sa.Column("high", sa.Numeric(10, 5), nullable=True),
        sa.Column("low", sa.Numeric(10, 5), nullable=True),
        sa.Column("settle", sa.Numeric(10, 5), nullable=True),
        sa.Column("volume", sa.Integer, nullable=True),
        sa.Column("open_interest", sa.Integer, nullable=True),
        sa.Column("source", sa.String(30), nullable=False, server_default="nasdaq_data_link"),
        sa.UniqueConstraint(
            "date", "contract",
            name="uq_cme_date_contract",
        ),
    )

    # ------------------------------------------------------------------
    # 10. regime_states
    # ------------------------------------------------------------------
    op.create_table(
        "regime_states",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pair", sa.String(10), nullable=False),
        sa.Column("regime", sa.String(15), nullable=False),
        sa.Column("adx_value", sa.Numeric(8, 4), nullable=True),
        sa.Column("di_plus", sa.Numeric(8, 4), nullable=True),
        sa.Column("di_minus", sa.Numeric(8, 4), nullable=True),
        sa.Column("bb_width_pct", sa.Numeric(5, 2), nullable=True),
        sa.Column("primary_confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("hmm_state", sa.Integer, nullable=True),
        sa.Column("hmm_probability", sa.Numeric(5, 4), nullable=True),
        sa.Column("detectors_agree", sa.Boolean, nullable=True),
        sa.Column("atr_ratio", sa.Numeric(8, 4), nullable=True),
        sa.UniqueConstraint(
            "timestamp", "pair",
            name="uq_regime_ts_pair",
        ),
    )

    # ------------------------------------------------------------------
    # 11. variance_risk_premium
    # ------------------------------------------------------------------
    op.create_table(
        "variance_risk_premium",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("pair", sa.String(10), nullable=False, server_default="EUR_USD"),
        sa.Column("implied_vol_1m", sa.Numeric(8, 4), nullable=True),
        sa.Column("realized_vol_1m", sa.Numeric(8, 4), nullable=True),
        sa.Column("vrp", sa.Numeric(8, 4), nullable=True),
        sa.Column("vrp_zscore", sa.Numeric(8, 4), nullable=True),
        sa.Column("source", sa.String(20), nullable=False, server_default="cme_nasdaq"),
        sa.UniqueConstraint(
            "date", "pair",
            name="uq_vrp_date_pair",
        ),
    )

    # ------------------------------------------------------------------
    # 12. month_end_flows
    # ------------------------------------------------------------------
    op.create_table(
        "month_end_flows",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("date", sa.Date, nullable=False),
        sa.Column("sp500_return_mtd", sa.Numeric(8, 4), nullable=True),
        sa.Column("stoxx600_return_mtd", sa.Numeric(8, 4), nullable=True),
        sa.Column("performance_diff", sa.Numeric(8, 4), nullable=True),
        sa.Column("flow_signal", sa.Numeric(5, 4), nullable=True),
        sa.Column("business_days_to_month_end", sa.Integer, nullable=True),
        sa.UniqueConstraint("date", name="uq_month_end_flow_date"),
    )

    # ------------------------------------------------------------------
    # 13. em_fx_stress
    # ------------------------------------------------------------------
    op.create_table(
        "em_fx_stress",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("usd_mxn_change_1d", sa.Numeric(8, 4), nullable=True),
        sa.Column("usd_zar_change_1d", sa.Numeric(8, 4), nullable=True),
        sa.Column("usd_try_change_1d", sa.Numeric(8, 4), nullable=True),
        sa.Column("composite_zscore", sa.Numeric(8, 4), nullable=True),
        sa.Column("stress_flag", sa.Boolean, nullable=True),
        sa.UniqueConstraint("timestamp", name="uq_emfx_stress_ts"),
    )

    # ------------------------------------------------------------------
    # 14. signals
    # ------------------------------------------------------------------
    op.create_table(
        "signals",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("pair", sa.String(10), nullable=False),
        sa.Column("direction", sa.String(10), nullable=False),
        sa.Column("strength", sa.Numeric(5, 4), nullable=False),
        sa.Column("regime", sa.String(15), nullable=False),
        sa.Column("entry_price", sa.Numeric(10, 5), nullable=True),
        sa.Column("stop_loss", sa.Numeric(10, 5), nullable=True),
        sa.Column("take_profit", sa.Numeric(10, 5), nullable=True),
        sa.Column("atr", sa.Numeric(10, 5), nullable=True),
        sa.Column("position_size", sa.Numeric(12, 2), nullable=True),
        sa.Column("technical_score", sa.Numeric(5, 4), nullable=True),
        sa.Column("macro_score", sa.Numeric(5, 4), nullable=True),
        sa.Column("cross_asset_score", sa.Numeric(5, 4), nullable=True),
        sa.Column("sentiment_score", sa.Numeric(5, 4), nullable=True),
        sa.Column("llm_conviction", sa.Numeric(5, 4), nullable=True),
        sa.Column("final_confidence", sa.Numeric(5, 4), nullable=True),
        sa.Column("llm_direction", sa.String(10), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("user_action", sa.String(20), nullable=True),
        sa.Column("user_notes", sa.Text, nullable=True),
    )
    op.create_index("idx_signals_status", "signals", ["status"])
    op.create_index("idx_signals_pair_created", "signals", ["pair", "created_at"])

    # ------------------------------------------------------------------
    # 15. agent_reasoning
    # ------------------------------------------------------------------
    op.create_table(
        "agent_reasoning",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "signal_id",
            sa.Integer,
            sa.ForeignKey("signals.id"),
            nullable=False,
        ),
        sa.Column("agent_name", sa.String(50), nullable=False),
        sa.Column("role", sa.String(50), nullable=False),
        sa.Column("input_summary", sa.Text, nullable=True),
        sa.Column("output", sa.Text, nullable=False),
        sa.Column("model_used", sa.String(50), nullable=True),
        sa.Column("tokens_used", sa.Integer, nullable=True),
        sa.Column("cost_usd", sa.Numeric(8, 6), nullable=True),
        sa.Column("latency_ms", sa.Integer, nullable=True),
        sa.Column("memories_used", sa.JSON, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("idx_agent_reasoning_signal", "agent_reasoning", ["signal_id"])

    # ------------------------------------------------------------------
    # 16. trades
    # ------------------------------------------------------------------
    op.create_table(
        "trades",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "signal_id",
            sa.Integer,
            sa.ForeignKey("signals.id"),
            nullable=False,
        ),
        sa.Column("oanda_trade_id", sa.String(50), nullable=True),
        sa.Column("pair", sa.String(10), nullable=False),
        sa.Column("direction", sa.String(10), nullable=False),
        sa.Column("entry_price", sa.Numeric(10, 5), nullable=False),
        sa.Column("entry_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("exit_price", sa.Numeric(10, 5), nullable=True),
        sa.Column("exit_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stop_loss", sa.Numeric(10, 5), nullable=True),
        sa.Column("take_profit", sa.Numeric(10, 5), nullable=True),
        sa.Column("position_size", sa.Numeric(12, 2), nullable=True),
        sa.Column("pnl_pips", sa.Numeric(10, 1), nullable=True),
        sa.Column("pnl_usd", sa.Numeric(12, 2), nullable=True),
        sa.Column("exit_reason", sa.String(30), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("idx_trades_signal", "trades", ["signal_id"])
    op.create_index("idx_trades_status", "trades", ["status"])
    op.create_index("idx_trades_pair_time", "trades", ["pair", "entry_time"])

    # ------------------------------------------------------------------
    # 17. reflections
    # ------------------------------------------------------------------
    op.create_table(
        "reflections",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column(
            "trade_id",
            sa.Integer,
            sa.ForeignKey("trades.id"),
            nullable=False,
        ),
        sa.Column(
            "signal_id",
            sa.Integer,
            sa.ForeignKey("signals.id"),
            nullable=False,
        ),
        sa.Column("reflection_text", sa.Text, nullable=False),
        sa.Column("most_predictive", sa.String(50), nullable=True),
        sa.Column("least_predictive", sa.String(50), nullable=True),
        sa.Column("lesson_summary", sa.Text, nullable=False),
        sa.Column("weights_before", sa.JSON, nullable=True),
        sa.Column("weights_after", sa.JSON, nullable=True),
        sa.Column("model_used", sa.String(50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("idx_reflections_trade", "reflections", ["trade_id"])
    op.create_index("idx_reflections_signal", "reflections", ["signal_id"])


def downgrade() -> None:
    op.drop_table("reflections")
    op.drop_table("trades")
    op.drop_table("agent_reasoning")
    op.drop_table("signals")
    op.drop_table("em_fx_stress")
    op.drop_table("month_end_flows")
    op.drop_table("variance_risk_premium")
    op.drop_table("regime_states")
    op.drop_table("cme_futures")
    op.drop_table("cross_asset_prices")
    op.drop_table("news_articles")
    op.drop_table("retail_sentiment")
    op.drop_table("cot_reports")
    op.drop_table("economic_events")
    op.drop_table("macro_indicators")
    op.drop_table("technical_indicators")
    op.drop_table("ohlcv")
