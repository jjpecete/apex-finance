"""Tests for trading strategies with synthetic historical data snapshots (T083).

Tests each strategy with carefully constructed DataSnapshot objects:
- Strategy A (TrendFollowing): Donchian breakout scenarios
- Strategy B (MeanReversion): Mean-reversion on ranging data
- Strategy C (EventDriven): Event-driven with surprise data
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from src.interfaces.data import (
    CrossAssetData,
    DataSnapshot,
    IndicatorSet,
    MacroContext,
    OHLCVBar,
    SentimentData,
)
from src.interfaces.signals import (
    RegimeState,
    RegimeType,
    SignalDirection,
)
from src.strategies.event_driven import EconomicEvent, EventDrivenStrategy
from src.strategies.mean_reversion import MeanReversionStrategy
from src.strategies.trend_following import TrendFollowingStrategy

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

_NOW = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)


def _make_bars(
    n: int,
    close_price: Decimal,
    base_time: datetime = _NOW,
) -> list[OHLCVBar]:
    """Generate n synthetic OHLCV bars at the given close price."""
    bars = []
    for i in range(n):
        bars.append(
            OHLCVBar(
                timestamp=base_time - timedelta(hours=n - i),
                open=close_price - Decimal("0.00050"),
                high=close_price + Decimal("0.00120"),
                low=close_price - Decimal("0.00080"),
                close=close_price,
                volume=1200 + i * 10,
            )
        )
    return bars


def _make_snapshot(
    regime_type: RegimeType,
    close_price: Decimal,
    indicators: IndicatorSet,
    macro: MacroContext | None = None,
    sentiment: SentimentData | None = None,
    cross_asset: CrossAssetData | None = None,
    timestamp: datetime = _NOW,
) -> DataSnapshot:
    """Build a DataSnapshot with given regime, indicators, and optional overrides."""
    if macro is None:
        macro = MacroContext(
            fed_funds_rate=Decimal("5.25"),
            ecb_deposit_rate=Decimal("4.00"),
            us_cpi_yoy=Decimal("3.20"),
            eu_cpi_yoy=Decimal("2.80"),
            us_gdp_qoq=Decimal("2.10"),
            eu_gdp_qoq=Decimal("0.30"),
            rate_differential=Decimal("1.25"),
        )

    if sentiment is None:
        sentiment = SentimentData(
            cot_net_speculative=12_500,
            cot_net_spec_pct_52w=Decimal("50.00"),
            retail_long_pct=Decimal("45.00"),
            retail_short_pct=Decimal("55.00"),
            news_sentiment_avg=Decimal("0.10"),
        )

    if cross_asset is None:
        cross_asset = CrossAssetData(
            dxy=Decimal("104.00"),
            us10y=Decimal("4.35"),
            de10y=Decimal("2.45"),
            xau_usd=Decimal("2025.50"),
            sp500_return_mtd=Decimal("0.012"),
            stoxx600_return_mtd=Decimal("0.008"),
            vrp_zscore=Decimal("0.45"),
            em_stress_flag=False,
        )

    return DataSnapshot(
        ohlcv_h1=_make_bars(100, close_price),
        ohlcv_h4=_make_bars(25, close_price),
        ohlcv_d=_make_bars(5, close_price),
        indicators=indicators,
        macro=macro,
        sentiment=sentiment,
        cross_asset=cross_asset,
        regime=RegimeState(
            regime=regime_type,
            confidence=Decimal("0.80"),
            adx_value=indicators.adx_14,
            detectors_agree=True,
        ),
        timestamp=timestamp,
    )


# ===========================================================================
# Strategy A: Trend Following (Donchian Breakout)
# ===========================================================================


class TestTrendFollowingStrategy:
    """Tests for Strategy A with synthetic trending data."""

    @pytest.fixture()
    def strategy(self) -> TrendFollowingStrategy:
        """Create a TrendFollowingStrategy with default config."""
        return TrendFollowingStrategy()

    # -----------------------------------------------------------------------
    # Donchian Breakout Scenarios
    # -----------------------------------------------------------------------

    def test_long_breakout_above_donchian_high(
        self, strategy: TrendFollowingStrategy
    ) -> None:
        """Price at/above Donchian(20) high should produce a LONG signal.

        Conditions: ADX > 25, price >= donchian_high, macro aligns,
        COT not extreme.
        """
        indicators = IndicatorSet(
            adx_14=Decimal("32.00"),
            atr_14=Decimal("0.00650"),
            donchian_high=Decimal("1.09200"),
            donchian_low=Decimal("1.07800"),
            rsi_14=Decimal("65.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.09200"),  # At donchian high
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        assert signal.direction == SignalDirection.LONG
        assert signal.strategy_id == "trend_following"
        assert signal.timeframe == "H4"

    def test_short_breakout_below_donchian_low(
        self, strategy: TrendFollowingStrategy
    ) -> None:
        """Price at/below Donchian(20) low should produce a SHORT signal.

        For SHORT: macro requires negative rate_differential.
        """
        indicators = IndicatorSet(
            adx_14=Decimal("30.00"),
            atr_14=Decimal("0.00650"),
            donchian_high=Decimal("1.09200"),
            donchian_low=Decimal("1.07800"),
            rsi_14=Decimal("35.00"),
        )

        macro = MacroContext(
            fed_funds_rate=Decimal("3.00"),
            ecb_deposit_rate=Decimal("4.50"),
            rate_differential=Decimal("-1.50"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.07800"),  # At donchian low
            indicators=indicators,
            macro=macro,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        assert signal.direction == SignalDirection.SHORT

    def test_no_breakout_no_signal(
        self, strategy: TrendFollowingStrategy
    ) -> None:
        """Price between Donchian high and low should produce no signal."""
        indicators = IndicatorSet(
            adx_14=Decimal("30.00"),
            atr_14=Decimal("0.00650"),
            donchian_high=Decimal("1.09200"),
            donchian_low=Decimal("1.07800"),
            rsi_14=Decimal("55.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),  # Between high and low
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_adx_below_threshold_no_signal(
        self, strategy: TrendFollowingStrategy
    ) -> None:
        """ADX below threshold (25) should reject signal even with breakout."""
        indicators = IndicatorSet(
            adx_14=Decimal("20.00"),  # Below 25 threshold
            atr_14=Decimal("0.00650"),
            donchian_high=Decimal("1.09200"),
            donchian_low=Decimal("1.07800"),
            rsi_14=Decimal("65.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.09200"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_cot_extreme_rejects_signal(
        self, strategy: TrendFollowingStrategy
    ) -> None:
        """COT in extreme territory (top/bottom 10%) should reject signal."""
        indicators = IndicatorSet(
            adx_14=Decimal("32.00"),
            atr_14=Decimal("0.00650"),
            donchian_high=Decimal("1.09200"),
            donchian_low=Decimal("1.07800"),
            rsi_14=Decimal("65.00"),
        )

        sentiment = SentimentData(
            cot_net_speculative=50000,
            cot_net_spec_pct_52w=Decimal("95.00"),  # Top 5% = extreme
            retail_long_pct=Decimal("45.00"),
            retail_short_pct=Decimal("55.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.09200"),
            indicators=indicators,
            sentiment=sentiment,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_macro_misaligned_rejects_signal(
        self, strategy: TrendFollowingStrategy
    ) -> None:
        """LONG signal with negative rate differential should be rejected.

        Rate differential < 0 means ECB rate > Fed rate, which
        favours EUR weakness (SHORT), not LONG.
        """
        indicators = IndicatorSet(
            adx_14=Decimal("32.00"),
            atr_14=Decimal("0.00650"),
            donchian_high=Decimal("1.09200"),
            donchian_low=Decimal("1.07800"),
            rsi_14=Decimal("65.00"),
        )

        macro = MacroContext(
            rate_differential=Decimal("-2.00"),  # ECB higher than Fed
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.09200"),
            indicators=indicators,
            macro=macro,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_wrong_regime_rejects_signal(
        self, strategy: TrendFollowingStrategy
    ) -> None:
        """Strategy A should only trade in TRENDING regime."""
        indicators = IndicatorSet(
            adx_14=Decimal("32.00"),
            atr_14=Decimal("0.00650"),
            donchian_high=Decimal("1.09200"),
            donchian_low=Decimal("1.07800"),
            rsi_14=Decimal("65.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.RANGING,  # Wrong regime
            close_price=Decimal("1.09200"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_stop_loss_and_take_profit_levels(
        self, strategy: TrendFollowingStrategy
    ) -> None:
        """LONG signal: SL should be 2x ATR below, TP 4x ATR above entry."""
        indicators = IndicatorSet(
            adx_14=Decimal("32.00"),
            atr_14=Decimal("0.00500"),  # Exact ATR for easy math
            donchian_high=Decimal("1.09000"),
            donchian_low=Decimal("1.07000"),
            rsi_14=Decimal("60.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.09000"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        # SL = entry - 2 * ATR = 1.09000 - 0.01000 = 1.08000
        assert signal.stop_loss == Decimal("1.08000"), (
            f"Expected SL 1.08000, got {signal.stop_loss}"
        )
        # TP = entry + 4 * ATR = 1.09000 + 0.02000 = 1.11000
        assert signal.take_profit == Decimal("1.11000"), (
            f"Expected TP 1.11000, got {signal.take_profit}"
        )

    def test_signal_has_component_scores(
        self, strategy: TrendFollowingStrategy
    ) -> None:
        """Signal should include all component scores."""
        indicators = IndicatorSet(
            adx_14=Decimal("32.00"),
            atr_14=Decimal("0.00650"),
            donchian_high=Decimal("1.09200"),
            donchian_low=Decimal("1.07800"),
            rsi_14=Decimal("65.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.09200"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        scores = signal.component_scores
        assert scores.technical > Decimal("0")
        assert scores.macro > Decimal("0")
        assert scores.sentiment >= Decimal("0")
        assert scores.cross_asset >= Decimal("0")


# ===========================================================================
# Strategy B: Mean Reversion
# ===========================================================================


class TestMeanReversionStrategy:
    """Tests for Strategy B with synthetic ranging data."""

    @pytest.fixture()
    def strategy(self) -> MeanReversionStrategy:
        """Create a MeanReversionStrategy with default config."""
        return MeanReversionStrategy()

    def test_long_setup_bb_lower_rsi_stoch(
        self, strategy: MeanReversionStrategy
    ) -> None:
        """Price at BB lower + RSI < 30 + Stoch < 20 => LONG signal.

        Classic mean-reversion long setup in a ranging market.
        """
        indicators = IndicatorSet(
            adx_14=Decimal("15.00"),  # Low ADX = ranging
            atr_14=Decimal("0.00200"),
            bb_upper=Decimal("1.09100"),
            bb_middle=Decimal("1.08500"),
            bb_lower=Decimal("1.07900"),
            bb_width=Decimal("0.01100"),
            rsi_14=Decimal("22.00"),  # Oversold
            stoch_k=Decimal("12.00"),  # Oversold
            stoch_d=Decimal("15.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.RANGING,
            close_price=Decimal("1.07880"),  # At/below BB lower
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        assert signal.direction == SignalDirection.LONG
        assert signal.strategy_id == "mean_reversion"
        # TP should be at BB middle
        assert signal.take_profit == Decimal("1.08500")

    def test_short_setup_bb_upper_rsi_stoch(
        self, strategy: MeanReversionStrategy
    ) -> None:
        """Price at BB upper + RSI > 70 + Stoch > 80 => SHORT signal.

        Classic mean-reversion short setup.
        """
        indicators = IndicatorSet(
            adx_14=Decimal("15.00"),
            atr_14=Decimal("0.00200"),
            bb_upper=Decimal("1.09100"),
            bb_middle=Decimal("1.08500"),
            bb_lower=Decimal("1.07900"),
            bb_width=Decimal("0.01100"),
            rsi_14=Decimal("78.00"),  # Overbought
            stoch_k=Decimal("85.00"),  # Overbought
            stoch_d=Decimal("82.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.RANGING,
            close_price=Decimal("1.09120"),  # At/above BB upper
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        assert signal.direction == SignalDirection.SHORT
        # TP should be at BB middle
        assert signal.take_profit == Decimal("1.08500")

    def test_no_signal_when_rsi_neutral(
        self, strategy: MeanReversionStrategy
    ) -> None:
        """Price at BB lower but RSI neutral (50) => no signal."""
        indicators = IndicatorSet(
            adx_14=Decimal("15.00"),
            atr_14=Decimal("0.00200"),
            bb_upper=Decimal("1.09100"),
            bb_middle=Decimal("1.08500"),
            bb_lower=Decimal("1.07900"),
            bb_width=Decimal("0.01100"),
            rsi_14=Decimal("50.00"),  # Neutral -- not oversold
            stoch_k=Decimal("12.00"),
            stoch_d=Decimal("15.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.RANGING,
            close_price=Decimal("1.07880"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_no_signal_when_stoch_neutral(
        self, strategy: MeanReversionStrategy
    ) -> None:
        """Price at BB lower + RSI oversold but Stoch neutral => no signal."""
        indicators = IndicatorSet(
            adx_14=Decimal("15.00"),
            atr_14=Decimal("0.00200"),
            bb_upper=Decimal("1.09100"),
            bb_middle=Decimal("1.08500"),
            bb_lower=Decimal("1.07900"),
            rsi_14=Decimal("22.00"),
            stoch_k=Decimal("50.00"),  # Neutral -- not oversold
            stoch_d=Decimal("48.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.RANGING,
            close_price=Decimal("1.07880"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_adx_too_high_rejects_signal(
        self, strategy: MeanReversionStrategy
    ) -> None:
        """ADX > 20 should reject mean-reversion signal (market is trending)."""
        indicators = IndicatorSet(
            adx_14=Decimal("25.00"),  # Too high for ranging
            atr_14=Decimal("0.00200"),
            bb_upper=Decimal("1.09100"),
            bb_middle=Decimal("1.08500"),
            bb_lower=Decimal("1.07900"),
            rsi_14=Decimal("22.00"),
            stoch_k=Decimal("12.00"),
            stoch_d=Decimal("15.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.RANGING,
            close_price=Decimal("1.07880"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_wrong_regime_rejects_signal(
        self, strategy: MeanReversionStrategy
    ) -> None:
        """Strategy B should only trade in RANGING regime."""
        indicators = IndicatorSet(
            adx_14=Decimal("15.00"),
            atr_14=Decimal("0.00200"),
            bb_upper=Decimal("1.09100"),
            bb_middle=Decimal("1.08500"),
            bb_lower=Decimal("1.07900"),
            rsi_14=Decimal("22.00"),
            stoch_k=Decimal("12.00"),
            stoch_d=Decimal("15.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,  # Wrong regime
            close_price=Decimal("1.07880"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_macro_strongly_opposing_rejects(
        self, strategy: MeanReversionStrategy
    ) -> None:
        """Strong macro opposition (|rate_diff| > 2%) should reject signal.

        LONG with rate_diff < -2% means strong opposing macro force.
        """
        indicators = IndicatorSet(
            adx_14=Decimal("15.00"),
            atr_14=Decimal("0.00200"),
            bb_upper=Decimal("1.09100"),
            bb_middle=Decimal("1.08500"),
            bb_lower=Decimal("1.07900"),
            rsi_14=Decimal("22.00"),
            stoch_k=Decimal("12.00"),
            stoch_d=Decimal("15.00"),
        )

        macro = MacroContext(
            rate_differential=Decimal("-3.00"),  # Strongly opposing LONG
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.RANGING,
            close_price=Decimal("1.07880"),
            indicators=indicators,
            macro=macro,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_regime_change_exit(self) -> None:
        """should_exit_on_regime_change should return True for TRENDING/VOLATILE."""
        assert MeanReversionStrategy.should_exit_on_regime_change(RegimeType.TRENDING) is True
        assert MeanReversionStrategy.should_exit_on_regime_change(RegimeType.VOLATILE) is True
        assert MeanReversionStrategy.should_exit_on_regime_change(RegimeType.RANGING) is False
        assert MeanReversionStrategy.should_exit_on_regime_change(RegimeType.UNCERTAIN) is False

    def test_stop_loss_calculation(
        self, strategy: MeanReversionStrategy
    ) -> None:
        """LONG signal: SL should be 1x ATR below entry."""
        indicators = IndicatorSet(
            adx_14=Decimal("15.00"),
            atr_14=Decimal("0.00300"),  # 30 pips ATR
            bb_upper=Decimal("1.09100"),
            bb_middle=Decimal("1.08500"),
            bb_lower=Decimal("1.07900"),
            rsi_14=Decimal("22.00"),
            stoch_k=Decimal("12.00"),
            stoch_d=Decimal("15.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.RANGING,
            close_price=Decimal("1.07880"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        # SL = entry - 1 * ATR = 1.07880 - 0.00300 = 1.07580
        expected_sl = Decimal("1.07880") - Decimal("0.00300")
        assert signal.stop_loss == expected_sl


# ===========================================================================
# Strategy C: Event-Driven
# ===========================================================================


class TestEventDrivenStrategy:
    """Tests for Strategy C with economic event surprise data."""

    @pytest.fixture()
    def strategy(self) -> EventDrivenStrategy:
        """Create an EventDrivenStrategy with default config."""
        return EventDrivenStrategy()

    def _make_event(
        self,
        name: str = "NFP",
        surprise_sd: Decimal = Decimal("1.50"),
        actual: Decimal = Decimal("250000"),
        forecast: Decimal = Decimal("200000"),
        release_time: datetime | None = None,
    ) -> EconomicEvent:
        """Create a test EconomicEvent."""
        if release_time is None:
            release_time = _NOW - timedelta(minutes=30)  # 30 min ago

        return EconomicEvent(
            name=name,
            release_time=release_time,
            actual=actual,
            forecast=forecast,
            surprise_sd=surprise_sd,
        )

    def test_tier1_positive_surprise_long(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """NFP positive surprise (> 0.75 SD) should produce a LONG signal.

        Positive US economic surprise -> USD strength -> LONG EUR/USD context:
        the event module interprets positive NFP surprise as LONG.
        """
        event = self._make_event(
            name="NFP",
            surprise_sd=Decimal("1.50"),  # > 0.75 threshold
        )
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("25.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        assert signal.direction == SignalDirection.LONG
        assert signal.strategy_id == "event_driven"
        assert signal.timeframe == "H1"

    def test_tier1_negative_surprise_short(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """NFP negative surprise should produce a SHORT signal."""
        event = self._make_event(
            name="NFP",
            surprise_sd=Decimal("-1.50"),
        )
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("25.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        assert signal.direction == SignalDirection.SHORT

    def test_tier2_below_threshold_no_signal(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """CPI surprise below Tier 2 threshold (1.0 SD) => no signal."""
        event = self._make_event(
            name="CPI",
            surprise_sd=Decimal("0.80"),  # Below 1.0 threshold
        )
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("25.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_tier2_above_threshold_signal(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """CPI surprise above Tier 2 threshold (1.0 SD) => signal."""
        event = self._make_event(
            name="CPI",
            surprise_sd=Decimal("1.50"),  # Above 1.0 threshold
        )
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("25.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        assert signal.direction == SignalDirection.LONG

    def test_eu_event_opposite_direction(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """ECB positive surprise => EUR strength => SHORT on EUR/USD.

        ECB events have opposite directional interpretation.
        """
        event = self._make_event(
            name="ECB",
            surprise_sd=Decimal("1.50"),  # Positive EU surprise
        )
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("25.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        assert signal.direction == SignalDirection.SHORT

    def test_outside_time_window_no_signal(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """Event released > 3 hours ago should produce no signal."""
        event = self._make_event(
            name="NFP",
            surprise_sd=Decimal("1.50"),
            release_time=_NOW - timedelta(hours=4),  # Too old
        )
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("25.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_too_early_window_no_signal(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """Event released < 5 minutes ago should produce no signal."""
        event = self._make_event(
            name="NFP",
            surprise_sd=Decimal("1.50"),
            release_time=_NOW - timedelta(minutes=2),  # Too recent
        )
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("25.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_no_event_no_signal(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """No event injected should produce no signal."""
        indicators = IndicatorSet(
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("25.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_unknown_event_no_signal(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """Unknown event name should produce no signal."""
        event = self._make_event(
            name="UNKNOWN_EVENT",
            surprise_sd=Decimal("2.00"),
        )
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("25.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is None

    def test_event_driven_works_in_all_regimes(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """Event-driven should accept all regime types."""
        regime_filter = strategy.get_regime_filter()

        assert RegimeType.TRENDING in regime_filter
        assert RegimeType.RANGING in regime_filter
        assert RegimeType.VOLATILE in regime_filter
        assert RegimeType.UNCERTAIN in regime_filter

    def test_volatile_regime_tightens_sl(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """In VOLATILE regime, SL should be tightened to 1x ATR (from 1.5x)."""
        event = self._make_event(
            name="NFP",
            surprise_sd=Decimal("1.50"),
        )
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00500"),  # 50 pips ATR
            adx_14=Decimal("30.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.VOLATILE,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        # In VOLATILE: SL = entry - 1.0 * ATR (tightened from 1.5)
        # LONG: SL = 1.08500 - 0.00500 = 1.08000
        assert signal.stop_loss == Decimal("1.08000"), (
            f"Expected tightened SL 1.08000, got {signal.stop_loss}"
        )

    def test_normal_regime_normal_sl(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """In non-VOLATILE regime, SL should be 1.5x ATR."""
        event = self._make_event(
            name="NFP",
            surprise_sd=Decimal("1.50"),
        )
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00500"),
            adx_14=Decimal("30.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal = strategy.generate_signal(snapshot)

        assert signal is not None
        # LONG: SL = 1.08500 - 1.5 * 0.00500 = 1.08500 - 0.00750 = 1.07750
        expected_sl = Decimal("1.08500") - Decimal("0.00500") * Decimal("1.5")
        assert signal.stop_loss == expected_sl, (
            f"Expected SL {expected_sl}, got {signal.stop_loss}"
        )

    def test_event_cleared_after_evaluation(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """Pending event should be cleared after evaluation."""
        event = self._make_event(name="NFP", surprise_sd=Decimal("1.50"))
        strategy.set_event(event)

        indicators = IndicatorSet(
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("25.00"),
        )

        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        # First call: should produce signal and clear event
        signal1 = strategy.generate_signal(snapshot)
        assert signal1 is not None

        # Second call: no event pending, should produce no signal
        signal2 = strategy.generate_signal(snapshot)
        assert signal2 is None

    def test_negative_surprise_higher_strength(
        self, strategy: EventDrivenStrategy
    ) -> None:
        """Negative surprise should boost strength by 20%.

        The negative_surprise_boost config is 1.20.
        """
        # Positive surprise
        event_pos = self._make_event(name="NFP", surprise_sd=Decimal("1.50"))
        strategy.set_event(event_pos)

        indicators = IndicatorSet(atr_14=Decimal("0.00650"), adx_14=Decimal("25.00"))
        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=Decimal("1.08500"),
            indicators=indicators,
        )

        signal_pos = strategy.generate_signal(snapshot)
        assert signal_pos is not None

        # Negative surprise (same magnitude)
        strategy_neg = EventDrivenStrategy()
        event_neg = self._make_event(name="NFP", surprise_sd=Decimal("-1.50"))
        strategy_neg.set_event(event_neg)

        signal_neg = strategy_neg.generate_signal(snapshot)
        assert signal_neg is not None

        # Negative surprise should have higher strength due to 1.20 boost
        assert signal_neg.strength > signal_pos.strength, (
            f"Negative surprise strength ({signal_neg.strength}) should exceed "
            f"positive surprise strength ({signal_pos.strength})"
        )
