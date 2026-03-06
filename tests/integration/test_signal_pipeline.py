"""End-to-end integration tests for the signal generation pipeline (T032).

Tests the full pipeline from DataSnapshot through strategy evaluation to
Signal production, using mock dependencies where needed (PositionSizer,
PortfolioManager, MetaLabeler).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from src.interfaces.data import (
    CrossAssetData,
    DataSnapshot,
    IndicatorSet,
    MacroContext,
    OHLCVBar,
    SentimentData,
)
from src.interfaces.risk import PortfolioSnapshot, PositionSizeResult
from src.interfaces.signals import (
    ComponentScores,
    RegimeState,
    RegimeType,
    SignalDirection,
    SignalStatus,
)
from src.signals.generator import SignalGenerator
from src.strategies.event_driven import EventDrivenStrategy
from src.strategies.mean_reversion import MeanReversionStrategy
from src.strategies.trend_following import TrendFollowingStrategy

# ---------------------------------------------------------------------------
# Shared constants and helpers
# ---------------------------------------------------------------------------

_NOW = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)


def _make_bars(n: int, close_price: Decimal) -> list[OHLCVBar]:
    """Generate n synthetic OHLCV bars at the given close price."""
    bars = []
    for i in range(n):
        bars.append(
            OHLCVBar(
                timestamp=_NOW - timedelta(hours=n - i),
                open=close_price - Decimal("0.00050"),
                high=close_price + Decimal("0.00120"),
                low=close_price - Decimal("0.00080"),
                close=close_price,
                volume=1200,
            )
        )
    return bars


def _make_snapshot(
    regime_type: RegimeType,
    close_price: Decimal = Decimal("1.08500"),
    indicators: IndicatorSet | None = None,
) -> DataSnapshot:
    """Build a DataSnapshot with given regime and optional indicator overrides."""
    if indicators is None:
        indicators = IndicatorSet(
            rsi_14=Decimal("56.00"),
            macd_line=Decimal("0.000230"),
            macd_signal=Decimal("0.000180"),
            macd_histogram=Decimal("0.000050"),
            ema_50=Decimal("1.08320"),
            ema_200=Decimal("1.07850"),
            bb_upper=Decimal("1.09100"),
            bb_middle=Decimal("1.08500"),
            bb_lower=Decimal("1.07900"),
            bb_width=Decimal("0.011070"),
            atr_14=Decimal("0.00650"),
            adx_14=Decimal("30.00"),
            di_plus=Decimal("28.00"),
            di_minus=Decimal("15.00"),
            donchian_high=Decimal("1.09200"),
            donchian_low=Decimal("1.07800"),
            stoch_k=Decimal("62.00"),
            stoch_d=Decimal("58.00"),
        )

    return DataSnapshot(
        ohlcv_h1=_make_bars(100, close_price),
        ohlcv_h4=_make_bars(25, close_price),
        ohlcv_d=_make_bars(5, close_price),
        indicators=indicators,
        macro=MacroContext(
            fed_funds_rate=Decimal("5.25"),
            ecb_deposit_rate=Decimal("4.00"),
            us_cpi_yoy=Decimal("3.20"),
            eu_cpi_yoy=Decimal("2.80"),
            us_gdp_qoq=Decimal("2.10"),
            eu_gdp_qoq=Decimal("0.30"),
            rate_differential=Decimal("1.25"),
        ),
        sentiment=SentimentData(
            cot_net_speculative=12_500,
            cot_net_spec_pct_52w=Decimal("50.00"),
            retail_long_pct=Decimal("45.00"),
            retail_short_pct=Decimal("55.00"),
            news_sentiment_avg=Decimal("0.10"),
        ),
        cross_asset=CrossAssetData(
            dxy=Decimal("104.00"),
            us10y=Decimal("4.35"),
            de10y=Decimal("2.45"),
            xau_usd=Decimal("2025.50"),
            sp500_return_mtd=Decimal("0.012"),
            stoxx600_return_mtd=Decimal("0.008"),
            vrp_zscore=Decimal("0.45"),
            em_stress_flag=False,
        ),
        regime=RegimeState(
            regime=regime_type,
            confidence=Decimal("0.80"),
            adx_value=Decimal("30.00"),
            detectors_agree=True,
        ),
        timestamp=_NOW,
    )


# ---------------------------------------------------------------------------
# Mock dependencies
# ---------------------------------------------------------------------------


def _mock_portfolio_manager() -> MagicMock:
    """Create a mock PortfolioManager that allows all trades."""
    pm = MagicMock()
    pm.can_open_trade.return_value = (True, "")
    pm.get_snapshot.return_value = PortfolioSnapshot(
        balance=Decimal("50000"),
        nav=Decimal("50000"),
        unrealized_pl=Decimal("0"),
        drawdown_pct=Decimal("0"),
        max_drawdown_pct=Decimal("0"),
        open_trade_count=0,
        cppi_multiplier=Decimal("1.0"),
        aggregate_risk_pct=Decimal("0.01"),
    )
    return pm


def _mock_position_sizer(units: int = 10_000) -> MagicMock:
    """Create a mock PositionSizer that returns a fixed size."""
    sizer = MagicMock()
    sizer.calculate.return_value = PositionSizeResult(
        units=units,
        pct_of_capital=Decimal("0.015"),
        layers={"base": Decimal("10000")},
    )
    return sizer


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestFullPipelineTrending:
    """Pipeline with TRENDING regime -> Strategy A evaluates."""

    def test_full_pipeline_trending_regime(self) -> None:
        """DataSnapshot with TRENDING regime should route to Strategy A
        and produce a signal when breakout conditions are met.
        """
        # Setup: close at Donchian high for breakout
        close_price = Decimal("1.09200")  # == donchian_high
        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=close_price,
        )

        strategy_a = TrendFollowingStrategy()
        strategy_b = MeanReversionStrategy()

        generator = SignalGenerator(
            strategies=[strategy_a, strategy_b],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
        )

        signals = generator.generate(snapshot)

        assert len(signals) >= 1, "Expected at least one signal from Strategy A"

        # Verify the signal came from trend_following
        trend_signals = [s for s in signals if s.strategy_id == "trend_following"]
        assert len(trend_signals) >= 1, (
            f"Expected trend_following signal, got strategies: "
            f"{[s.strategy_id for s in signals]}"
        )

        signal = trend_signals[0]
        assert signal.direction == SignalDirection.LONG


@pytest.mark.integration
class TestFullPipelineRanging:
    """Pipeline with RANGING regime -> Strategy B evaluates."""

    def test_full_pipeline_ranging_regime(self) -> None:
        """DataSnapshot with RANGING regime should route to Strategy B
        and produce a signal when mean-reversion conditions are met.
        """
        indicators = IndicatorSet(
            rsi_14=Decimal("25.00"),  # oversold
            macd_line=Decimal("0.000230"),
            macd_signal=Decimal("0.000180"),
            macd_histogram=Decimal("0.000050"),
            ema_50=Decimal("1.08320"),
            ema_200=Decimal("1.07850"),
            bb_upper=Decimal("1.09100"),
            bb_middle=Decimal("1.08500"),
            bb_lower=Decimal("1.08000"),
            bb_width=Decimal("0.011070"),
            atr_14=Decimal("0.00200"),  # small ATR for good R:R
            adx_14=Decimal("15.00"),  # ranging
            di_plus=Decimal("18.00"),
            di_minus=Decimal("16.00"),
            donchian_high=Decimal("1.09200"),
            donchian_low=Decimal("1.07800"),
            stoch_k=Decimal("15.00"),  # oversold
            stoch_d=Decimal("18.00"),
        )

        # Close at/below BB lower for LONG setup
        close_price = Decimal("1.07950")

        snapshot = _make_snapshot(
            regime_type=RegimeType.RANGING,
            close_price=close_price,
            indicators=indicators,
        )

        strategy_a = TrendFollowingStrategy()
        strategy_b = MeanReversionStrategy()

        generator = SignalGenerator(
            strategies=[strategy_a, strategy_b],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
        )

        signals = generator.generate(snapshot)

        # Strategy A should be filtered (RANGING != TRENDING)
        trend_signals = [s for s in signals if s.strategy_id == "trend_following"]
        assert len(trend_signals) == 0, (
            "Strategy A should not produce signals in RANGING regime"
        )

        # Strategy B should produce a signal
        mr_signals = [s for s in signals if s.strategy_id == "mean_reversion"]
        assert len(mr_signals) >= 1, (
            "Expected mean_reversion signal in RANGING regime"
        )

        signal = mr_signals[0]
        assert signal.direction == SignalDirection.LONG


@pytest.mark.integration
class TestFullPipelineNoSignal:
    """Pipeline with conditions that produce no signal."""

    def test_full_pipeline_no_signal(self) -> None:
        """UNCERTAIN regime with no conditions met should produce an empty list.

        Strategy A filters out UNCERTAIN. Strategy B also filters it out.
        Only Strategy C (event-driven) accepts all regimes, but without
        an event injected it produces nothing.
        """
        snapshot = _make_snapshot(
            regime_type=RegimeType.UNCERTAIN,
            close_price=Decimal("1.08500"),  # no breakout, no BB touch
        )

        strategy_a = TrendFollowingStrategy()
        strategy_b = MeanReversionStrategy()
        strategy_c = EventDrivenStrategy()  # no event set

        generator = SignalGenerator(
            strategies=[strategy_a, strategy_b, strategy_c],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
        )

        signals = generator.generate(snapshot)

        assert len(signals) == 0, (
            f"Expected no signals, got {len(signals)}: "
            f"{[s.strategy_id for s in signals]}"
        )


@pytest.mark.integration
class TestSignalRequiredFields:
    """Verify that produced Signal objects have all required fields."""

    def test_signal_has_all_required_fields(self) -> None:
        """A Signal produced by the pipeline must contain all required fields:
        id, direction, entry, SL, TP, units, confidence, regime, component_scores.
        """
        close_price = Decimal("1.09200")
        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=close_price,
        )

        strategy_a = TrendFollowingStrategy()

        generator = SignalGenerator(
            strategies=[strategy_a],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
        )

        signals = generator.generate(snapshot)
        assert len(signals) >= 1, "Need at least one signal to verify fields"

        signal = signals[0]

        # Required fields as per the Signal dataclass
        assert isinstance(signal.id, UUID), "Signal.id must be a UUID"
        assert isinstance(signal.direction, SignalDirection), (
            "Signal.direction must be a SignalDirection"
        )
        assert isinstance(signal.entry_price, Decimal), (
            "Signal.entry_price must be a Decimal"
        )
        assert isinstance(signal.stop_loss, Decimal), (
            "Signal.stop_loss must be a Decimal"
        )
        assert isinstance(signal.take_profit, Decimal), (
            "Signal.take_profit must be a Decimal"
        )
        assert isinstance(signal.position_size_units, int), (
            "Signal.position_size_units must be an int"
        )
        assert signal.position_size_units > 0, (
            "Signal.position_size_units must be > 0"
        )
        assert isinstance(signal.confidence, Decimal), (
            "Signal.confidence must be a Decimal"
        )
        assert Decimal("0") <= signal.confidence <= Decimal("1"), (
            f"Confidence must be in [0, 1], got {signal.confidence}"
        )
        assert isinstance(signal.regime, str), "Signal.regime must be a string"
        assert signal.regime in {"trending", "ranging", "volatile", "uncertain"}, (
            f"Invalid regime: {signal.regime}"
        )
        assert isinstance(signal.component_scores, ComponentScores), (
            "Signal.component_scores must be a ComponentScores"
        )
        assert isinstance(signal.strategy_id, str), (
            "Signal.strategy_id must be a string"
        )
        assert isinstance(signal.timeframe, str), (
            "Signal.timeframe must be a string"
        )
        assert isinstance(signal.risk_reward_ratio, Decimal), (
            "Signal.risk_reward_ratio must be a Decimal"
        )
        assert signal.risk_reward_ratio > Decimal("0"), (
            f"R:R must be > 0, got {signal.risk_reward_ratio}"
        )
        assert isinstance(signal.expected_value, Decimal), (
            "Signal.expected_value must be a Decimal"
        )
        assert isinstance(signal.status, SignalStatus), (
            "Signal.status must be a SignalStatus"
        )
        assert signal.status == SignalStatus.GENERATED, (
            f"New signal should be GENERATED, got {signal.status}"
        )
        assert isinstance(signal.expiry, datetime), (
            "Signal.expiry must be a datetime"
        )
        assert signal.expiry > signal.timestamp, (
            "Expiry must be after timestamp"
        )

    def test_signal_component_scores_complete(self) -> None:
        """ComponentScores must have all 6 fields populated."""
        close_price = Decimal("1.09200")
        snapshot = _make_snapshot(
            regime_type=RegimeType.TRENDING,
            close_price=close_price,
        )

        strategy_a = TrendFollowingStrategy()

        generator = SignalGenerator(
            strategies=[strategy_a],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
        )

        signals = generator.generate(snapshot)
        assert len(signals) >= 1

        scores = signals[0].component_scores

        assert isinstance(scores.technical, Decimal)
        assert isinstance(scores.macro, Decimal)
        assert isinstance(scores.sentiment, Decimal)
        assert isinstance(scores.cross_asset, Decimal)
        assert isinstance(scores.meta_label, Decimal)
        assert isinstance(scores.llm_modulation, Decimal)
