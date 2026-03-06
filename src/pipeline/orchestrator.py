"""Pipeline orchestrator: composes all components for a full analysis cycle."""

from __future__ import annotations

from dataclasses import asdict
from typing import TYPE_CHECKING

import structlog

from src.risk.portfolio import PortfolioManager
from src.risk.position_sizer import PositionSizer
from src.signals.generator import SignalGenerator
from src.strategies.event_driven import EventDrivenStrategy
from src.strategies.mean_reversion import MeanReversionStrategy
from src.strategies.trend_following import TrendFollowingStrategy

if TYPE_CHECKING:
    from decimal import Decimal

    from src.config.settings import Settings
    from src.interfaces.signals import Signal, SignalDirection

logger = structlog.get_logger(__name__)

_DEFAULT_BALANCE = "100000.00"


class _LLMConfidenceModulator:
    """Wrapper that uses LLMOrchestrator to build context for ConfidenceModulator.

    The SignalGenerator calls modulate(base_confidence, direction, context)
    where context = {"snapshot": DataSnapshot}.  This wrapper extracts
    headlines from the data pipeline and runs the full LLM pipeline
    (CB classification → FinBERT sentiment → self-consistency → FAISS)
    then delegates to the underlying ConfidenceModulator.
    """

    def __init__(self, llm_orchestrator, data_pipeline=None) -> None:
        self._llm = llm_orchestrator
        self._data_pipeline = data_pipeline
        self.last_result: dict | None = None

    def modulate(
        self,
        base_confidence: Decimal,
        direction: SignalDirection,
        context: dict,
    ) -> Decimal:
        headlines = []
        if self._data_pipeline is not None:
            headlines = getattr(self._data_pipeline, "last_headlines", [])

        llm_result = self._llm.process({
            "cb_text": "",  # No CB text in real-time; only at FOMC meetings
            "headlines": headlines,
            "event_description": "",
            "base_confidence": base_confidence,
            "direction": direction,
        })

        self.last_result = llm_result
        return llm_result.get("final_confidence", base_confidence)


class PipelineOrchestrator:
    """Wire together data pipeline, strategies, risk, and signal generation."""

    def __init__(self, settings: Settings, *, demo: bool = False) -> None:
        self._settings = settings
        self._demo = demo
        self._last_llm_status: dict | None = None
        self._last_cycle_report: dict | None = None

        # Data pipeline
        if demo:
            from src.pipeline.demo_data import DemoDataPipeline

            self._data_pipeline = DemoDataPipeline()
            self._client = None
        else:
            from src.pipeline.data_pipeline import DataPipeline

            self._data_pipeline = DataPipeline(settings)

            # OANDA is optional — only used for account sync if configured
            self._client = None
            if settings.oanda.api_key and settings.oanda.account_id:
                try:
                    from src.clients.oanda import OandaClient

                    self._client = OandaClient(
                        api_key=settings.oanda.api_key,
                        account_id=settings.oanda.account_id,
                        base_url=settings.oanda.base_url,
                    )
                    logger.info("oanda_client_initialized")
                except Exception:
                    logger.warning("oanda_client_init_failed_using_default_balance")
                    self._client = None
            else:
                logger.info("oanda_not_configured_using_default_balance")

        # Strategies
        strategies = [
            TrendFollowingStrategy(settings.strategy_a),
            MeanReversionStrategy(settings.strategy_b),
            EventDrivenStrategy(settings.strategy_c),
        ]
        self._strategies = strategies

        # Finnhub client ref (for event calendar injection)
        self._finnhub = None
        if not demo and hasattr(self._data_pipeline, "_finnhub"):
            self._finnhub = self._data_pipeline._finnhub

        # Risk components
        self._sizer = PositionSizer()
        self._portfolio = PortfolioManager(settings.risk)

        # Meta-labeling model (optional — uses default P=0.60 if no trained model)
        meta_labeler = self._init_meta_labeler()

        # LLM components (optional — gracefully skip if model loading fails)
        confidence_modulator = self._init_llm_components()

        # Trust weights from settings
        trust_weights = {
            "technical": settings.trust_weights.technical,
            "macro": settings.trust_weights.macro,
            "cross_asset": settings.trust_weights.cross_asset,
            "sentiment": settings.trust_weights.sentiment,
        }

        # Signal generator
        self._generator = SignalGenerator(
            strategies=strategies,
            position_sizer=self._sizer,
            portfolio_manager=self._portfolio,
            meta_labeler=meta_labeler,
            confidence_modulator=confidence_modulator,
            risk_config=settings.risk,
            trust_weights=trust_weights,
        )

        # Database (optional — used for signal persistence)
        self._db_available = False
        if not demo and settings.database.url:
            try:
                from src.data.repository import init_db

                init_db(settings.database.url)
                self._db_available = True
            except Exception:
                logger.warning("db_init_failed_signals_not_persisted")

        # Reflection engine (optional — for post-trade learning)
        self._reflection = None
        try:
            from src.execution.reflection import ReflectionEngine

            self._reflection = ReflectionEngine(
                initial_weights=trust_weights.copy(),
            )
            logger.info("reflection_engine_initialized")
        except Exception:
            logger.info("reflection_engine_unavailable")

    @staticmethod
    def _init_meta_labeler():
        """Initialize the meta-labeling adapter.

        Returns MetaLabelAdapter or None if dependencies unavailable.
        """
        try:
            from src.meta_labeling.adapter import MetaLabelAdapter
            return MetaLabelAdapter()
        except Exception:
            logger.info("meta_labeler_unavailable_using_default")
            return None

    def _init_llm_components(self) -> _LLMConfidenceModulator | None:
        """Initialize LLM pipeline components.

        Returns a confidence modulator wrapper, or None if models can't load.
        All components are optional — if any fail, the pipeline still runs
        without LLM modulation.
        """
        try:
            from src.llm.cb_classifier import CBClassifier
            from src.llm.confidence import ConfidenceModulator
            from src.llm.orchestrator import LLMOrchestrator
            from src.llm.self_consistency import SelfConsistencyChecker
            from src.llm.sentiment import SentimentAnalyzer

            cb_classifier = CBClassifier()
            sentiment_analyzer = SentimentAnalyzer()
            self_consistency = SelfConsistencyChecker()
            confidence_modulator = ConfidenceModulator()

            # Similarity finder is optional (requires FAISS index)
            similarity_finder = None
            try:
                from src.llm.similarity import SimilarityFinder
                similarity_finder = SimilarityFinder()
            except Exception:
                logger.debug("similarity_finder_init_skipped")

            llm_orchestrator = LLMOrchestrator(
                cb_classifier=cb_classifier,
                sentiment_analyzer=sentiment_analyzer,
                similarity_finder=similarity_finder,
                self_consistency=self_consistency,
                confidence_modulator=confidence_modulator,
            )

            data_pipeline = None if self._demo else self._data_pipeline
            wrapper = _LLMConfidenceModulator(llm_orchestrator, data_pipeline)
            logger.info("llm_components_initialized")
            return wrapper
        except Exception:
            logger.info("llm_components_unavailable_skipping_modulation")
            return None

    def run_cycle(self, pair: str = "EUR_USD") -> list[Signal]:
        """Execute one full analysis cycle.

        1. Sync portfolio from broker (or set default balance)
        2. Build data snapshot
        3. Persist snapshot data to DB
        4. Generate signals
        """
        import time as _time
        from datetime import UTC, datetime

        logger.info("cycle_start", pair=pair, demo=self._demo)
        cycle_start = _time.monotonic()
        stages: list[dict] = []

        # 1. Update portfolio
        t0 = _time.monotonic()
        self._sync_portfolio()
        stages.append({
            "name": "portfolio_sync",
            "status": "completed",
            "duration_ms": round((_time.monotonic() - t0) * 1000, 2),
            "outputs": {},
            "filter_reason": None,
        })

        # 2. Build data snapshot
        t0 = _time.monotonic()
        snapshot = self._data_pipeline.build_snapshot(pair)
        stages.append({
            "name": "data_snapshot",
            "status": "completed",
            "duration_ms": round((_time.monotonic() - t0) * 1000, 2),
            "outputs": {"pair": pair},
            "filter_reason": None,
        })

        # 3. Persist snapshot to DB
        t0 = _time.monotonic()
        self._persist_snapshot(snapshot, pair)
        stages.append({
            "name": "persist_snapshot",
            "status": "completed",
            "duration_ms": round((_time.monotonic() - t0) * 1000, 2),
            "outputs": {},
            "filter_reason": None,
        })

        # 4. Generate signals
        t0 = _time.monotonic()
        signals = self._generator.generate(snapshot)
        stages.append({
            "name": "signal_generation",
            "status": "completed",
            "duration_ms": round((_time.monotonic() - t0) * 1000, 2),
            "outputs": {"signals_count": len(signals)},
            "filter_reason": None,
        })

        # Store LLM status from the confidence modulator (if available)
        llm_modulator = getattr(self._generator, "_confidence_modulator", None)
        if llm_modulator is not None and isinstance(llm_modulator, _LLMConfidenceModulator):
            llm_result = llm_modulator.last_result
            if llm_result is not None:
                self._last_llm_status = {
                    "cb_classification": llm_result.get("cb_classification"),
                    "sentiment_details": llm_result.get("sentiment_details", []),
                    "sentiment_aggregate": (
                        float(llm_result["news_sentiment"])
                        if llm_result.get("news_sentiment") is not None
                        else None
                    ),
                    "self_consistency": llm_result.get("self_consistency"),
                    "confidence_modulation": llm_result.get("confidence_modulation"),
                    "models_loaded": llm_result.get("models_loaded", []),
                    "timestamp": datetime.now(UTC).isoformat(),
                }

        # Build cycle report
        cycle_duration = round(_time.monotonic() - cycle_start, 2)
        self._last_cycle_report = {
            "timestamp": datetime.now(UTC).isoformat(),
            "duration_seconds": cycle_duration,
            "signals_generated": len(signals),
            "stages": stages,
        }

        logger.info(
            "cycle_complete",
            pair=pair,
            signals_generated=len(signals),
        )
        return signals

    def _persist_snapshot(self, snapshot, pair: str) -> None:
        """Persist candles, indicators, macro, regime, cross-asset to DB.

        Uses check-before-insert to handle duplicate records gracefully
        when the pipeline runs multiple times per day.
        """
        if not self._db_available:
            return

        try:
            from datetime import UTC, datetime
            from datetime import date as date_type
            from decimal import Decimal

            from sqlalchemy import select

            from src.data.models import OHLCV as OHLCV_ORM
            from src.data.models import (
                COTReport,
                CrossAssetPrice,
                MacroIndicator,
                NewsArticle,
                TechnicalIndicator,
            )
            from src.data.models import RegimeState as RegimeORM
            from src.data.repository import get_session, upsert_candles

            with get_session() as session:
                # --- Candles (already handles duplicates) ---
                for timeframe, bars in [
                    ("H1", snapshot.ohlcv_h1),
                    ("H4", snapshot.ohlcv_h4),
                    ("D", snapshot.ohlcv_d),
                ]:
                    orm_candles = [
                        OHLCV_ORM(
                            timestamp=bar.timestamp,
                            pair=pair,
                            timeframe=timeframe,
                            open=bar.open,
                            high=bar.high,
                            low=bar.low,
                            close=bar.close,
                            tick_volume=bar.volume if bar.volume else None,
                            source="yfinance",
                        )
                        for bar in bars[-50:]
                    ]
                    count = upsert_candles(session, orm_candles)
                    if count:
                        logger.debug("candles_persisted", timeframe=timeframe, new=count)

                # --- Technical Indicators (upsert by timestamp+pair+timeframe) ---
                ind = snapshot.indicators
                existing_ti = session.scalars(
                    select(TechnicalIndicator).where(
                        TechnicalIndicator.timestamp == snapshot.timestamp,
                        TechnicalIndicator.pair == pair,
                        TechnicalIndicator.timeframe == "H4",
                    )
                ).first()
                ti_values = {
                    "rsi_14": ind.rsi_14 or Decimal("0"),
                    "macd_line": ind.macd_line or Decimal("0"),
                    "macd_signal": ind.macd_signal or Decimal("0"),
                    "macd_histogram": ind.macd_histogram or Decimal("0"),
                    "ema_50": ind.ema_50 or Decimal("0"),
                    "ema_200": ind.ema_200 or Decimal("0"),
                    "bb_upper": ind.bb_upper or Decimal("0"),
                    "bb_middle": ind.bb_middle or Decimal("0"),
                    "bb_lower": ind.bb_lower or Decimal("0"),
                    "bb_width": ind.bb_width or Decimal("0"),
                    "atr_14": ind.atr_14 or Decimal("0"),
                    "adx_14": ind.adx_14 or Decimal("0"),
                    "stoch_k": ind.stoch_k or Decimal("0"),
                    "stoch_d": ind.stoch_d or Decimal("0"),
                }
                if existing_ti:
                    for k, v in ti_values.items():
                        setattr(existing_ti, k, v)
                else:
                    session.add(TechnicalIndicator(
                        timestamp=snapshot.timestamp, pair=pair, timeframe="H4",
                        **ti_values,
                    ))

                # --- Regime (upsert by timestamp+pair) ---
                regime = snapshot.regime
                existing_regime = session.scalars(
                    select(RegimeORM).where(
                        RegimeORM.timestamp == snapshot.timestamp,
                        RegimeORM.pair == pair,
                    )
                ).first()
                if existing_regime:
                    existing_regime.regime = regime.regime.value
                    existing_regime.adx_value = regime.adx_value
                    existing_regime.primary_confidence = regime.confidence
                    existing_regime.detectors_agree = regime.detectors_agree
                else:
                    session.add(RegimeORM(
                        timestamp=snapshot.timestamp, pair=pair,
                        regime=regime.regime.value,
                        adx_value=regime.adx_value,
                        primary_confidence=regime.confidence,
                        detectors_agree=regime.detectors_agree,
                    ))

                # --- Macro (upsert by date+indicator_name+source) ---
                macro = snapshot.macro
                today = date_type.today()
                macro_map = [
                    ("fed_funds_rate", macro.fed_funds_rate, "US", "FRED"),
                    ("ecb_deposit_rate", macro.ecb_deposit_rate, "EU", "ECB"),
                    ("us_cpi_yoy", macro.us_cpi_yoy, "US", "FRED"),
                    ("eu_cpi_yoy", macro.eu_cpi_yoy, "EU", "ECB"),
                    ("us_gdp_qoq", macro.us_gdp_qoq, "US", "FRED"),
                    ("eu_gdp_qoq", macro.eu_gdp_qoq, "EU", "ECB"),
                ]
                for name, value, country, source in macro_map:
                    if value is None:
                        continue
                    existing = session.scalars(
                        select(MacroIndicator).where(
                            MacroIndicator.date == today,
                            MacroIndicator.indicator_name == name,
                            MacroIndicator.source == source,
                        )
                    ).first()
                    if existing:
                        existing.value = value
                    else:
                        session.add(MacroIndicator(
                            date=today, indicator_name=name, value=value,
                            country=country, source=source,
                        ))

                # --- Cross-Asset (upsert by date+asset+source) ---
                ca = snapshot.cross_asset
                ca_map = [
                    ("dxy", ca.dxy),
                    ("us10y", ca.us10y),
                    ("de10y", ca.de10y),
                    ("xau_usd", ca.xau_usd),
                    ("sp500_return_mtd", ca.sp500_return_mtd),
                    ("stoxx600_return_mtd", ca.stoxx600_return_mtd),
                    ("vrp_zscore", ca.vrp_zscore),
                ]
                for asset, value in ca_map:
                    if value is None:
                        continue
                    existing = session.scalars(
                        select(CrossAssetPrice).where(
                            CrossAssetPrice.date == today,
                            CrossAssetPrice.asset == asset,
                            CrossAssetPrice.source == "yfinance",
                        )
                    ).first()
                    if existing:
                        existing.value = value
                    else:
                        session.add(CrossAssetPrice(
                            date=today, asset=asset, value=value, source="yfinance",
                        ))

                # --- COT (upsert by report_date+instrument) ---
                sent = snapshot.sentiment
                if sent.cot_net_speculative is not None:
                    existing_cot = session.scalars(
                        select(COTReport).where(
                            COTReport.report_date == today,
                            COTReport.instrument == "EURO_FX",
                        )
                    ).first()
                    if existing_cot:
                        existing_cot.net_speculative = sent.cot_net_speculative
                        existing_cot.net_spec_pct_52w = sent.cot_net_spec_pct_52w
                    else:
                        session.add(COTReport(
                            report_date=today, data_date=today,
                            instrument="EURO_FX",
                            net_speculative=sent.cot_net_speculative,
                            net_spec_pct_52w=sent.cot_net_spec_pct_52w,
                            source="cftc",
                        ))

                # --- Economic Calendar Events ---
                from src.data.models import EconomicEvent

                calendar_events = getattr(self._data_pipeline, "last_calendar_events", [])
                for evt in calendar_events:
                    title = evt.get("title", "")
                    if not title:
                        continue
                    evt_time = None
                    date_str = evt.get("date", "")
                    if date_str:
                        try:
                            evt_time = datetime.fromisoformat(date_str)
                        except (ValueError, TypeError):
                            evt_time = datetime.now(UTC)
                    else:
                        evt_time = datetime.now(UTC)
                    # Ensure timezone-aware
                    if evt_time.tzinfo is None:
                        evt_time = evt_time.replace(tzinfo=UTC)

                    existing_evt = session.scalars(
                        select(EconomicEvent).where(
                            EconomicEvent.event_time == evt_time,
                            EconomicEvent.event_name == title,
                            EconomicEvent.country == evt.get("country", ""),
                        )
                    ).first()
                    if existing_evt is None:
                        from src.clients.economic_calendar import EconomicCalendarClient

                        max_val = Decimal("99999999999")  # Numeric(15,4) limit
                        forecast_val = EconomicCalendarClient.parse_numeric(evt.get("forecast", ""))
                        previous_val = EconomicCalendarClient.parse_numeric(evt.get("previous", ""))
                        forecast_dec = Decimal(str(forecast_val)) if forecast_val is not None else None
                        previous_dec = Decimal(str(previous_val)) if previous_val is not None else None
                        # Skip values that overflow the DB column
                        if forecast_dec is not None and abs(forecast_dec) > max_val:
                            forecast_dec = None
                        if previous_dec is not None and abs(previous_dec) > max_val:
                            previous_dec = None
                        session.add(EconomicEvent(
                            event_time=evt_time,
                            country=evt.get("country", ""),
                            event_name=title,
                            impact=evt.get("impact", "Low"),
                            forecast=forecast_dec,
                            previous=previous_dec,
                            source="forexfactory",
                        ))

                # --- News Articles (skip duplicates by published_at+headline) ---
                news_raw = getattr(self._data_pipeline, "last_news_raw", [])
                for article in news_raw:
                    headline = article.get("headline", "")
                    if not headline:
                        continue
                    ts = article.get("datetime")
                    pub_at = (
                        datetime.fromtimestamp(ts, tz=UTC)
                        if ts
                        else datetime.now(UTC)
                    )
                    existing_news = session.scalars(
                        select(NewsArticle).where(
                            NewsArticle.published_at == pub_at,
                            NewsArticle.headline == headline,
                        )
                    ).first()
                    if existing_news is None:
                        session.add(NewsArticle(
                            published_at=pub_at, headline=headline,
                            summary=article.get("summary", ""),
                            source_name=article.get("source", ""),
                            source_url=article.get("url", ""),
                            sentiment_score=sent.news_sentiment_avg,
                            source_api="finnhub",
                        ))

                session.commit()
                logger.info("snapshot_persisted")

        except Exception:
            logger.exception("snapshot_persistence_failed")

    @property
    def last_llm_status(self) -> dict | None:
        """Return the last LLM pipeline status dict."""
        return self._last_llm_status

    @property
    def last_cycle_report(self) -> dict | None:
        """Return the last cycle report dict."""
        return self._last_cycle_report

    def get_status(self) -> dict:
        """Fetch account summary and return as a status dict."""
        self._sync_portfolio()

        snapshot = self._portfolio.get_snapshot()
        return {
            "balance": float(snapshot.balance),
            "nav": float(snapshot.nav),
            "unrealized_pl": float(snapshot.unrealized_pl),
            "drawdown_pct": float(snapshot.drawdown_pct),
            "max_drawdown_pct": float(snapshot.max_drawdown_pct),
            "open_trade_count": snapshot.open_trade_count,
            "cppi_multiplier": float(snapshot.cppi_multiplier),
            "aggregate_risk_pct": float(snapshot.aggregate_risk_pct),
        }

    def persist_signals(self, signals: list[Signal]) -> None:
        """Persist generated signals to the database."""
        if not self._db_available or not signals:
            return

        try:
            from src.data.models import Signal as SignalORM
            from src.data.repository import get_session, save_signal

            with get_session() as session:
                for sig in signals:
                    signal_orm = SignalORM(
                        pair="EUR_USD",
                        direction=sig.direction.value,
                        strength=sig.confidence,
                        regime=sig.regime,
                        entry_price=sig.entry_price,
                        stop_loss=sig.stop_loss,
                        take_profit=sig.take_profit,
                        position_size=sig.position_size_pct,
                        technical_score=sig.component_scores.technical,
                        macro_score=sig.component_scores.macro,
                        cross_asset_score=sig.component_scores.cross_asset,
                        sentiment_score=sig.component_scores.sentiment,
                        llm_conviction=sig.component_scores.llm_modulation,
                        final_confidence=sig.confidence,
                        status=sig.status.value,
                    )
                    save_signal(session, signal_orm)

            logger.info("signals_persisted", count=len(signals))
        except Exception:
            logger.exception("signal_persistence_failed")

    def check_and_inject_events(self) -> None:
        """Poll economic calendar and inject significant events into Strategy C.

        Uses ForexFactory calendar (via data pipeline) as primary source.
        Falls back to Finnhub if configured and ForexFactory unavailable.
        """
        try:
            from datetime import UTC, datetime
            from decimal import Decimal

            from src.clients.economic_calendar import EconomicCalendarClient
            from src.data.surprise import (
                calculate_surprise,
                classify_event_tier,
                is_significant_surprise,
            )
            from src.strategies.event_driven import EconomicEvent as StrategyEvent

            # Try ForexFactory calendar first (free, no key needed)
            calendar_events = getattr(self._data_pipeline, "last_calendar_events", [])
            if not calendar_events:
                # Fetch directly if not already in pipeline
                cal = getattr(self._data_pipeline, "_calendar", None)
                if cal is not None:
                    calendar_events = cal.fetch_today(impact="High")

            for event in calendar_events:
                forecast_str = event.get("forecast", "")
                previous_str = event.get("previous", "")

                forecast = EconomicCalendarClient.parse_numeric(forecast_str)
                previous = EconomicCalendarClient.parse_numeric(previous_str)
                if forecast is None or previous is None:
                    continue

                name = event.get("title", "")
                impact = event.get("impact", "Low")
                if impact.lower() not in ("high", "medium"):
                    continue

                tier = classify_event_tier(name)
                if tier == 0:
                    continue

                # Use previous as a proxy for "actual" when actual isn't yet released
                # This allows pre-event positioning based on forecast vs previous
                historical_std = abs(previous) * 0.1 if previous != 0 else 1.0
                surprise = calculate_surprise(forecast, previous, historical_std)

                if is_significant_surprise(surprise, tier):
                    evt_time = EconomicCalendarClient.parse_event_time(
                        event.get("date", "")
                    )
                    econ_event = StrategyEvent(
                        name=name,
                        release_time=evt_time or datetime.now(UTC),
                        actual=Decimal(str(forecast)),  # Pre-event: use forecast
                        forecast=Decimal(str(previous)),
                        surprise_sd=Decimal(str(round(surprise, 4))),
                    )
                    for strategy in self._strategies:
                        if hasattr(strategy, "set_event"):
                            strategy.set_event(econ_event)
                    logger.info(
                        "event_injected", name=name, surprise_sd=surprise
                    )
        except Exception:
            logger.exception("event_injection_failed")

    def reflect_on_trade(self, trade: dict, signal: dict) -> dict | None:
        """Run post-trade reflection and update trust weights."""
        if self._reflection is None:
            return None
        try:
            result = self._reflection.reflect(trade, signal)
            new_weights = self._reflection.get_weights()
            self._generator._trust_weights = new_weights
            return result
        except Exception:
            logger.exception("reflection_failed")
            return None

    def _sync_portfolio(self) -> None:
        """Sync portfolio from OANDA or use default balance."""
        if self._demo or self._client is None:
            self._portfolio.update_from_account({
                "balance": _DEFAULT_BALANCE,
                "nav": _DEFAULT_BALANCE,
                "unrealizedPL": "0.00",
            })
        else:
            try:
                account = self._client.get_account_summary()
                self._portfolio.update_from_account(account)
            except Exception:
                logger.exception("account_sync_failed_using_default")
                self._portfolio.update_from_account({
                    "balance": _DEFAULT_BALANCE,
                    "nav": _DEFAULT_BALANCE,
                    "unrealizedPL": "0.00",
                })

    @staticmethod
    def signal_to_dict(signal: Signal) -> dict:
        """Convert a Signal dataclass to a dict for format_signal_card."""
        d = asdict(signal)
        # Convert UUID and enums to strings for display
        d["id"] = str(signal.id)
        d["direction"] = signal.direction.value
        d["status"] = signal.status.value
        d["timestamp"] = str(signal.timestamp)
        d["expiry"] = str(signal.expiry)
        # Component scores are already a dict from asdict
        return d
