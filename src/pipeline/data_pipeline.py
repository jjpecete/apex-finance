"""Data pipeline: fetches market data from multiple sources and builds a DataSnapshot.

Sources:
- yfinance: FX candles (H1/H4/D) and cross-asset data
- FRED: US macro indicators (fed funds rate, CPI, GDP)
- ECB: Euro-area macro (deposit rate, HICP, GDP, bond yields)
- Finnhub: Forex news headlines for sentiment
- CFTC/COT: Commitments of Traders positioning data
- Myfxbook: Retail sentiment (optional)
- CME/Nasdaq: Options implied volatility for VRP (optional)
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

import pandas as pd
import structlog

from src.clients.ecb import ECBClient
from src.clients.yfinance_client import YFinanceClient
from src.data.indicators import calculate_all
from src.interfaces.data import (
    CrossAssetData,
    DataSnapshot,
    IndicatorSet,
    MacroContext,
    OHLCVBar,
    SentimentData,
)
from src.interfaces.signals import RegimeState, RegimeType
from src.regime.adx_detector import ADXRegimeDetector

if TYPE_CHECKING:
    from src.config.settings import Settings

logger = structlog.get_logger(__name__)


class DataPipeline:
    """Fetch multi-source data, compute indicators, detect regime, build snapshot."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

        # Required clients (always available)
        self._yfinance = YFinanceClient()
        self._ecb = ECBClient()

        # FRED (requires API key)
        self._fred = None
        if settings.api_keys.fred_api_key:
            from src.clients.fred import FredClient
            self._fred = FredClient(api_key=settings.api_keys.fred_api_key)

        # Optional clients (initialised only if configured)
        self._finnhub = None
        if settings.api_keys.finnhub_api_key:
            from src.clients.finnhub import FinnhubClient
            self._finnhub = FinnhubClient(api_key=settings.api_keys.finnhub_api_key)

        self._cot = None
        try:
            from src.clients.cot import COTClient
            self._cot = COTClient(app_token=settings.api_keys.cftc_app_token)
        except Exception:
            logger.debug("cot_client_init_skipped")

        self._myfxbook = None
        if settings.api_keys.myfxbook_email and settings.api_keys.myfxbook_password:
            from src.clients.myfxbook import MyfxbookClient
            self._myfxbook = MyfxbookClient(
                email=settings.api_keys.myfxbook_email,
                password=settings.api_keys.myfxbook_password,
            )

        self._cme = None
        if settings.api_keys.nasdaq_data_link_api_key:
            from src.clients.cme import CMEClient
            self._cme = CMEClient(api_key=settings.api_keys.nasdaq_data_link_api_key)

        # Economic calendar (ForexFactory feed — no API key needed)
        self._calendar = None
        try:
            from src.clients.economic_calendar import EconomicCalendarClient
            self._calendar = EconomicCalendarClient()
        except Exception:
            logger.debug("economic_calendar_client_init_skipped")

        # FinBERT sentiment analyzer (lazy-loaded on first use)
        self._sentiment_analyzer = None
        self._finbert_available: bool | None = None

        self._regime_detector = ADXRegimeDetector()

        # HMM regime detector (secondary — initialized lazily)
        self._hmm_detector = None
        self._hmm_initialized = False

        # Last fetched headlines — available for LLM orchestrator
        self.last_headlines: list[str] = []
        # Raw news articles for DB persistence
        self.last_news_raw: list[dict] = []
        # Last fetched calendar events for DB persistence
        self.last_calendar_events: list[dict] = []

    def build_snapshot(self, pair: str = "EUR_USD") -> DataSnapshot:
        """Build a complete DataSnapshot for the given pair."""
        logger.info("building_snapshot", pair=pair)

        # 1. Fetch candles (REQUIRED)
        ohlcv_h1, ohlcv_h4, ohlcv_d, df_h4 = self._fetch_candles(pair)

        # 2. Calculate indicators + detect regime on H4
        df_indicators = calculate_all(df_h4)
        regime_str, confidence = self._regime_detector.detect_from_indicators(
            df_indicators
        )
        last_row = df_indicators.iloc[-1]
        adx_val = float(last_row["adx_14"]) if pd.notna(last_row["adx_14"]) else None

        # HMM regime detection (secondary — needs 252+ daily returns)
        hmm_regime = self._update_hmm(ohlcv_d)
        detectors_agree = False
        if hmm_regime is not None:
            adx_trending = regime_str.upper() == "TRENDING"
            hmm_turbulent = hmm_regime == 1
            detectors_agree = adx_trending == hmm_turbulent

        regime_state = _to_regime_state(
            regime_str, confidence, adx_val, detectors_agree=detectors_agree
        )
        indicators = _df_to_indicator_set(df_indicators)

        # 3. Fetch macro data (REQUIRED — FRED + ECB)
        macro = self._fetch_macro()

        # 4. Fetch sentiment (OPTIONAL — Finnhub + COT + Myfxbook)
        sentiment = self._fetch_sentiment(pair)

        # 5. Fetch cross-asset data (OPTIONAL — yfinance + ECB + CME)
        cross_asset = self._fetch_cross_asset()

        # 6. Fetch economic calendar (OPTIONAL — ForexFactory)
        self._fetch_calendar()

        snapshot = DataSnapshot(
            ohlcv_h1=ohlcv_h1,
            ohlcv_h4=ohlcv_h4,
            ohlcv_d=ohlcv_d,
            indicators=indicators,
            macro=macro,
            sentiment=sentiment,
            cross_asset=cross_asset,
            regime=regime_state,
            timestamp=datetime.now(UTC),
        )

        logger.info(
            "snapshot_built",
            pair=pair,
            regime=regime_state.regime.value,
            confidence=float(regime_state.confidence),
            h1_bars=len(ohlcv_h1),
            h4_bars=len(ohlcv_h4),
            d_bars=len(ohlcv_d),
            has_macro=macro.fed_funds_rate is not None,
            has_sentiment=sentiment.news_sentiment_avg is not None,
        )
        return snapshot

    # ------------------------------------------------------------------
    # Sub-methods
    # ------------------------------------------------------------------

    def _fetch_candles(
        self, pair: str
    ) -> tuple[list[OHLCVBar], list[OHLCVBar], list[OHLCVBar], pd.DataFrame]:
        """Fetch H1, H4, and D candles from yfinance.

        Returns (bars_h1, bars_h4, bars_d, df_h4).
        """
        # Fetch H1 → resample to H4
        df_h1 = self._yfinance.fetch_candles(pair, interval="1h", count=500)
        df_h4 = self._yfinance.resample_to_h4(df_h1)

        # Fetch Daily separately
        df_d = self._yfinance.fetch_candles(pair, interval="1d", count=500)

        bars_h1 = _df_to_ohlcv_bars(df_h1)
        bars_h4 = _df_to_ohlcv_bars(df_h4)
        bars_d = _df_to_ohlcv_bars(df_d)

        return bars_h1, bars_h4, bars_d, df_h4

    def _fetch_macro(self) -> MacroContext:
        """Fetch macro data from FRED + ECB."""
        fed_funds_rate = None
        us_cpi_yoy = None
        us_gdp_qoq = None
        ecb_deposit_rate = None
        eu_cpi_yoy = None
        eu_gdp_qoq = None

        # FRED data
        if self._fred is not None:
            try:
                macro_data = self._fred.fetch_macro_indicators()

                ffr = macro_data.get("fed_funds_rate", {})
                if ffr.get("value") is not None:
                    fed_funds_rate = Decimal(str(ffr["value"]))

                cpi = macro_data.get("us_cpi_yoy", {})
                if cpi.get("value") is not None:
                    us_cpi_yoy = Decimal(str(cpi["value"]))

                gdp = macro_data.get("us_gdp_qoq", {})
                if gdp.get("value") is not None:
                    us_gdp_qoq = Decimal(str(gdp["value"]))
            except Exception:
                logger.exception("fred_macro_fetch_failed")

        # ECB data
        try:
            deposit_data = self._ecb.fetch_deposit_rate()
            if deposit_data.get("values") and deposit_data["values"][-1] is not None:
                ecb_deposit_rate = Decimal(str(deposit_data["values"][-1]))

            hicp_data = self._ecb.fetch_hicp()
            if hicp_data.get("values") and hicp_data["values"][-1] is not None:
                eu_cpi_yoy = Decimal(str(hicp_data["values"][-1]))

            gdp_data = self._ecb.fetch_gdp()
            if gdp_data.get("values") and gdp_data["values"][-1] is not None:
                eu_gdp_qoq = Decimal(str(gdp_data["values"][-1]))
        except Exception:
            logger.exception("ecb_macro_fetch_failed")

        # Rate differential
        rate_differential = None
        if fed_funds_rate is not None and ecb_deposit_rate is not None:
            rate_differential = fed_funds_rate - ecb_deposit_rate

        return MacroContext(
            fed_funds_rate=fed_funds_rate,
            ecb_deposit_rate=ecb_deposit_rate,
            us_cpi_yoy=us_cpi_yoy,
            eu_cpi_yoy=eu_cpi_yoy,
            us_gdp_qoq=us_gdp_qoq,
            eu_gdp_qoq=eu_gdp_qoq,
            rate_differential=rate_differential,
        )

    def _fetch_sentiment(self, pair: str) -> SentimentData:
        """Fetch sentiment data from Finnhub + COT + Myfxbook (all optional)."""
        news_sentiment_avg = None
        cot_net_speculative = None
        cot_net_spec_pct_52w = None
        retail_long_pct = None
        retail_short_pct = None

        # Finnhub news → sentiment (FinBERT if available, keyword fallback)
        if self._finnhub is not None:
            try:
                news = self._finnhub.fetch_news("forex")
                if news:
                    self.last_news_raw = news[:20]
                    headlines = [
                        article.get("headline", "")
                        for article in news[:20]
                        if article.get("headline")
                    ]
                    if headlines:
                        self.last_headlines = headlines
                        news_sentiment_avg = self._analyze_sentiment(headlines)
            except Exception:
                logger.exception("finnhub_sentiment_failed")

        # COT positioning
        if self._cot is not None:
            try:
                from src.clients.cot import COTClient

                reports = self._cot.fetch_legacy_report("099741", limit=52)
                if reports:
                    latest = reports[0]
                    net_spec = COTClient.calculate_net_speculative(latest)
                    cot_net_speculative = net_spec

                    history = [
                        COTClient.calculate_net_speculative(r) for r in reports
                    ]
                    pct = COTClient.calculate_pct_52w(net_spec, history)
                    cot_net_spec_pct_52w = Decimal(str(pct))
            except Exception:
                logger.exception("cot_sentiment_failed")

        # Myfxbook retail sentiment
        if self._myfxbook is not None:
            try:
                # Convert EUR_USD → EURUSD for Myfxbook
                mfx_pair = pair.replace("_", "")
                sentiment_data = self._myfxbook.fetch_sentiment(mfx_pair)
                if "error" not in sentiment_data:
                    long_pct = sentiment_data.get("long_pct")
                    short_pct = sentiment_data.get("short_pct")
                    if long_pct is not None:
                        retail_long_pct = Decimal(str(long_pct))
                    if short_pct is not None:
                        retail_short_pct = Decimal(str(short_pct))
            except Exception:
                logger.exception("myfxbook_sentiment_failed")

        return SentimentData(
            cot_net_speculative=cot_net_speculative,
            cot_net_spec_pct_52w=cot_net_spec_pct_52w,
            retail_long_pct=retail_long_pct,
            retail_short_pct=retail_short_pct,
            news_sentiment_avg=news_sentiment_avg,
        )

    def _analyze_sentiment(self, headlines: list[str]) -> Decimal:
        """Analyze headlines with FinBERT, falling back to keyword-based scoring."""
        # Try FinBERT on first call; cache availability
        if self._finbert_available is None:
            try:
                from src.llm.sentiment import SentimentAnalyzer
                self._sentiment_analyzer = SentimentAnalyzer()
                # Trigger model load with a test headline
                self._sentiment_analyzer.analyze(["test"])
                self._finbert_available = True
                logger.info("finbert_available")
            except Exception:
                self._finbert_available = False
                self._sentiment_analyzer = None
                logger.info("finbert_unavailable_using_keyword_fallback")

        if self._finbert_available and self._sentiment_analyzer is not None:
            try:
                results = self._sentiment_analyzer.analyze(headlines)
                return self._sentiment_analyzer.aggregate_sentiment(results)
            except Exception:
                logger.exception("finbert_analysis_failed_using_fallback")

        return _simple_headline_sentiment(headlines)

    def _fetch_cross_asset(self) -> CrossAssetData:
        """Fetch cross-asset data from yfinance + ECB + CME (optional)."""
        dxy = None
        us10y = None
        de10y = None
        xau_usd = None
        sp500_return_mtd = None
        stoxx600_return_mtd = None
        vrp_zscore = None

        # yfinance cross-asset
        try:
            cross = self._yfinance.fetch_cross_asset()
            if "dxy" in cross:
                dxy = Decimal(str(cross["dxy"]))
            if "us10y" in cross:
                us10y = Decimal(str(cross["us10y"]))
            if "gold" in cross:
                xau_usd = Decimal(str(cross["gold"]))
            if "sp500_return_mtd" in cross:
                sp500_return_mtd = Decimal(str(cross["sp500_return_mtd"]))
            if "stoxx600_return_mtd" in cross:
                stoxx600_return_mtd = Decimal(str(cross["stoxx600_return_mtd"]))
        except Exception:
            logger.exception("yfinance_cross_asset_failed")

        # ECB yields for DE 10Y
        try:
            yields_data = self._ecb.fetch_yields("10Y")
            if yields_data.get("values") and yields_data["values"][-1] is not None:
                de10y = Decimal(str(yields_data["values"][-1]))
        except Exception:
            logger.exception("ecb_yields_failed")

        # CME implied vol for VRP (optional)
        if self._cme is not None:
            try:
                from src.data.cross_asset import calculate_vrp

                options_data = self._cme.fetch_eurusd_options(limit=252)
                if options_data:
                    implied_vol = options_data.get("implied_vol")
                    realized_vol = options_data.get("realized_vol")
                    historical = options_data.get("historical_vrps", [])
                    if implied_vol is not None and realized_vol is not None:
                        vrp_result = calculate_vrp(
                            implied_vol, realized_vol, historical
                        )
                        vrp_zscore = Decimal(str(vrp_result["vrp_zscore"]))
            except Exception:
                logger.exception("cme_vrp_failed")

        return CrossAssetData(
            dxy=dxy,
            us10y=us10y,
            de10y=de10y,
            xau_usd=xau_usd,
            sp500_return_mtd=sp500_return_mtd,
            stoxx600_return_mtd=stoxx600_return_mtd,
            vrp_zscore=vrp_zscore,
        )

    def _fetch_calendar(self) -> None:
        """Fetch today's economic calendar events."""
        if self._calendar is None:
            return
        try:
            events = self._calendar.fetch_today()
            self.last_calendar_events = events
            logger.info("calendar_events_fetched", count=len(events))
        except Exception:
            logger.exception("calendar_fetch_failed")

    def _update_hmm(self, daily_bars: list[OHLCVBar]) -> int | None:
        """Initialize/update HMM detector with daily data, return state."""
        try:
            if self._hmm_detector is None:
                from src.regime.hmm_detector import OnlineHMMDetector

                self._hmm_detector = OnlineHMMDetector()

            if not self._hmm_initialized and len(daily_bars) >= 252:
                import numpy as np

                returns = []
                for i in range(1, len(daily_bars)):
                    prev = float(daily_bars[i - 1].close)
                    cur = float(daily_bars[i].close)
                    if prev > 0:
                        returns.append(cur / prev - 1.0)

                returns_arr = np.array(returns)
                vol_arr = (
                    pd.Series(returns_arr)
                    .rolling(20)
                    .std()
                    .fillna(returns_arr.std())
                    .values
                )

                self._hmm_detector.initialize(returns_arr, vol_arr)
                self._hmm_initialized = True

            if self._hmm_initialized and len(daily_bars) >= 2:
                prev = float(daily_bars[-2].close)
                cur = float(daily_bars[-1].close)
                ret = (cur / prev - 1.0) if prev > 0 else 0.0
                vol = abs(ret)
                state, _ = self._hmm_detector.update(ret, vol)
                return state
        except Exception:
            logger.debug("hmm_update_skipped")
        return None


# ---------------------------------------------------------------------------
# Static helpers
# ---------------------------------------------------------------------------


def _df_to_ohlcv_bars(df: pd.DataFrame) -> list[OHLCVBar]:
    """Convert a yfinance DataFrame to a list of OHLCVBar dataclasses."""
    bars: list[OHLCVBar] = []
    if df.empty:
        return bars

    for _, row in df.iterrows():
        ts = row.get("timestamp")
        if ts is None:
            ts = datetime.now(UTC)
        elif not isinstance(ts, datetime):
            ts = pd.Timestamp(ts).to_pydatetime()

        # Ensure timezone-aware
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)

        bars.append(
            OHLCVBar(
                timestamp=ts,
                open=Decimal(str(float(row["open"]))),
                high=Decimal(str(float(row["high"]))),
                low=Decimal(str(float(row["low"]))),
                close=Decimal(str(float(row["close"]))),
                volume=int(row.get("volume", 0)),
            )
        )
    return bars


def _df_to_indicator_set(df: pd.DataFrame) -> IndicatorSet:
    """Extract the last row of an indicators DataFrame into an IndicatorSet."""
    last = df.iloc[-1]

    def _dec(col: str) -> Decimal | None:
        val = last.get(col)
        if val is None or pd.isna(val):
            return None
        return Decimal(str(float(val)))

    return IndicatorSet(
        rsi_14=_dec("rsi_14"),
        macd_line=_dec("macd_line"),
        macd_signal=_dec("macd_signal"),
        macd_histogram=_dec("macd_histogram"),
        ema_50=_dec("ema_50"),
        ema_200=_dec("ema_200"),
        bb_upper=_dec("bb_upper"),
        bb_middle=_dec("bb_middle"),
        bb_lower=_dec("bb_lower"),
        bb_width=_dec("bb_width"),
        atr_14=_dec("atr_14"),
        adx_14=_dec("adx_14"),
        di_plus=_dec("di_plus"),
        di_minus=_dec("di_minus"),
        donchian_high=_dec("donchian_upper"),
        donchian_low=_dec("donchian_lower"),
        stoch_k=_dec("stoch_k"),
        stoch_d=_dec("stoch_d"),
    )


_REGIME_MAP: dict[str, RegimeType] = {
    "TRENDING": RegimeType.TRENDING,
    "RANGING": RegimeType.RANGING,
    "VOLATILE": RegimeType.VOLATILE,
    "UNCERTAIN": RegimeType.UNCERTAIN,
}


def _to_regime_state(
    regime_str: str,
    confidence: float,
    adx: float | None,
    *,
    detectors_agree: bool = False,
) -> RegimeState:
    """Convert a regime string + confidence to a RegimeState dataclass."""
    regime_type = _REGIME_MAP.get(regime_str.upper(), RegimeType.UNCERTAIN)
    return RegimeState(
        regime=regime_type,
        confidence=Decimal(str(confidence)),
        adx_value=Decimal(str(adx)) if adx is not None else None,
        detectors_agree=detectors_agree,
    )


def _simple_headline_sentiment(headlines: list[str]) -> Decimal:
    """Compute a simple keyword-based sentiment score from news headlines.

    Returns a Decimal in ``[-1.0, 1.0]``.  Uses basic positive/negative
    keyword matching as a lightweight fallback when FinBERT is not loaded.
    """
    positive = {
        "rally", "surge", "gain", "rise", "bullish", "hawkish", "strong",
        "growth", "recovery", "optimism", "upgrade", "beat", "positive",
        "higher", "up", "boost", "soar", "advance",
    }
    negative = {
        "fall", "drop", "decline", "bearish", "dovish", "weak", "recession",
        "crisis", "crash", "downgrade", "miss", "negative", "lower", "down",
        "plunge", "slump", "loss", "risk",
    }

    if not headlines:
        return Decimal("0")

    total_score = 0.0
    for headline in headlines:
        words = set(headline.lower().split())
        pos = len(words & positive)
        neg = len(words & negative)
        if pos + neg > 0:
            total_score += (pos - neg) / (pos + neg)

    avg = total_score / len(headlines)
    # Clamp to [-1, 1]
    avg = max(-1.0, min(1.0, avg))
    return Decimal(str(round(avg, 4)))
