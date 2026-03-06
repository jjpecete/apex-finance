"""Additional coverage tests for the signal generator (signals/generator.py).

Tests meta-labeling filter, confidence modulation, position sizing errors,
strategy selection, and edge paths through the pipeline.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock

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
)
from src.signals.generator import SignalGenerator

_NOW = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_bars(n: int, close_price: Decimal) -> list[OHLCVBar]:
    bars = []
    for i in range(n):
        bars.append(OHLCVBar(
            timestamp=_NOW - timedelta(hours=n - i),
            open=close_price - Decimal("0.00050"),
            high=close_price + Decimal("0.00120"),
            low=close_price - Decimal("0.00080"),
            close=close_price,
            volume=1200,
        ))
    return bars


def _make_snapshot(regime_type: RegimeType) -> DataSnapshot:
    return DataSnapshot(
        ohlcv_h1=_make_bars(100, Decimal("1.09200")),
        ohlcv_h4=_make_bars(25, Decimal("1.09200")),
        ohlcv_d=_make_bars(5, Decimal("1.09200")),
        indicators=IndicatorSet(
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
        ),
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
            cot_net_speculative=12500,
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


def _mock_portfolio_manager(allowed: bool = True) -> MagicMock:
    pm = MagicMock()
    pm.can_open_trade.return_value = (allowed, "" if allowed else "blocked")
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


def _mock_position_sizer(units: int = 10000) -> MagicMock:
    sizer = MagicMock()
    sizer.calculate.return_value = PositionSizeResult(
        units=units,
        pct_of_capital=Decimal("0.015"),
        layers={"base": Decimal("10000")},
    )
    return sizer


def _mock_strategy(name: str, regime_filter: list, candidate=None) -> MagicMock:
    strategy = MagicMock()
    strategy.get_name.return_value = name
    strategy.get_regime_filter.return_value = regime_filter
    strategy.generate_signal.return_value = candidate
    return strategy


def _mock_candidate(strategy_id: str = "test_strategy") -> MagicMock:
    candidate = MagicMock()
    candidate.strategy_id = strategy_id
    candidate.direction = SignalDirection.LONG
    candidate.entry_price = Decimal("1.09200")
    candidate.stop_loss = Decimal("1.07900")
    candidate.take_profit = Decimal("1.11800")
    candidate.strength = Decimal("0.70")
    candidate.timeframe = "H4"
    candidate.component_scores = ComponentScores(
        technical=Decimal("0.75"),
        macro=Decimal("0.60"),
        sentiment=Decimal("0.55"),
        cross_asset=Decimal("0.65"),
        meta_label=Decimal("0.70"),
        llm_modulation=Decimal("0.0"),
    )
    return candidate


# ---------------------------------------------------------------------------
# Tests: Strategy selection
# ---------------------------------------------------------------------------


class TestStrategySelection:
    """Tests for _select_strategies."""

    def test_selects_matching_regime(self) -> None:
        """Should select strategies whose regime filter includes current regime."""
        strat_a = _mock_strategy("A", [RegimeType.TRENDING])
        strat_b = _mock_strategy("B", [RegimeType.RANGING])
        gen = SignalGenerator(
            strategies=[strat_a, strat_b],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
        )
        regime = RegimeState(
            regime=RegimeType.TRENDING,
            confidence=Decimal("0.80"),
            adx_value=Decimal("30"),
            detectors_agree=True,
        )
        selected = gen._select_strategies(regime)
        assert len(selected) == 1
        assert selected[0].get_name() == "A"

    def test_selects_none_for_mismatch(self) -> None:
        """No strategies matching current regime should return empty list."""
        strat = _mock_strategy("A", [RegimeType.VOLATILE])
        gen = SignalGenerator(
            strategies=[strat],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
        )
        regime = RegimeState(
            regime=RegimeType.TRENDING,
            confidence=Decimal("0.80"),
            adx_value=Decimal("30"),
            detectors_agree=True,
        )
        selected = gen._select_strategies(regime)
        assert len(selected) == 0


# ---------------------------------------------------------------------------
# Tests: Meta-labeling
# ---------------------------------------------------------------------------


class TestMetaLabeling:
    """Tests for _apply_meta_label."""

    def test_default_meta_score_without_labeler(self) -> None:
        """Without a meta-labeler, should return default 0.60."""
        gen = SignalGenerator(
            strategies=[],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
            meta_labeler=None,
        )
        candidate = _mock_candidate()
        snapshot = _make_snapshot(RegimeType.TRENDING)
        score = gen._apply_meta_label(candidate, snapshot)
        assert score == Decimal("0.60")

    def test_meta_label_above_threshold(self) -> None:
        """Meta-labeler returning P > 0.50 should pass."""
        labeler = MagicMock()
        labeler.predict_probability.return_value = Decimal("0.75")
        gen = SignalGenerator(
            strategies=[],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
            meta_labeler=labeler,
        )
        score = gen._apply_meta_label(_mock_candidate(), _make_snapshot(RegimeType.TRENDING))
        assert score == Decimal("0.75")

    def test_meta_label_below_threshold(self) -> None:
        """Meta-labeler returning P < 0.50 should filter (return None)."""
        labeler = MagicMock()
        labeler.predict_probability.return_value = Decimal("0.30")
        gen = SignalGenerator(
            strategies=[],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
            meta_labeler=labeler,
        )
        score = gen._apply_meta_label(_mock_candidate(), _make_snapshot(RegimeType.TRENDING))
        assert score is None

    def test_meta_label_exception(self) -> None:
        """Meta-labeler raising exception should return None."""
        labeler = MagicMock()
        labeler.predict_probability.side_effect = RuntimeError("Model error")
        gen = SignalGenerator(
            strategies=[],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
            meta_labeler=labeler,
        )
        score = gen._apply_meta_label(_mock_candidate(), _make_snapshot(RegimeType.TRENDING))
        assert score is None


# ---------------------------------------------------------------------------
# Tests: Confidence modulation
# ---------------------------------------------------------------------------


class TestConfidenceModulation:
    """Tests for _apply_confidence_modulation."""

    def test_no_modulator_returns_base(self) -> None:
        """Without confidence modulator, should return base strength and 0 delta."""
        gen = SignalGenerator(
            strategies=[],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
            confidence_modulator=None,
        )
        candidate = _mock_candidate()
        final, delta = gen._apply_confidence_modulation(
            candidate, _make_snapshot(RegimeType.TRENDING)
        )
        assert final == candidate.strength
        assert delta == Decimal("0")

    def test_modulator_clamped_to_15pct(self) -> None:
        """Modulator should clamp delta to +/-15%."""
        modulator = MagicMock()
        # Return something way above base (0.70 + 0.50 = 1.20 -> delta=0.50)
        modulator.modulate.return_value = Decimal("1.20")
        gen = SignalGenerator(
            strategies=[],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
            confidence_modulator=modulator,
        )
        candidate = _mock_candidate()
        final, delta = gen._apply_confidence_modulation(
            candidate, _make_snapshot(RegimeType.TRENDING)
        )
        # Delta should be clamped to 0.15
        assert delta == Decimal("0.15")
        assert final == Decimal("0.85")

    def test_modulator_exception_returns_base(self) -> None:
        """Modulator raising exception should fall back to base strength."""
        modulator = MagicMock()
        modulator.modulate.side_effect = RuntimeError("LLM down")
        gen = SignalGenerator(
            strategies=[],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
            confidence_modulator=modulator,
        )
        candidate = _mock_candidate()
        final, delta = gen._apply_confidence_modulation(
            candidate, _make_snapshot(RegimeType.TRENDING)
        )
        assert final == candidate.strength
        assert delta == Decimal("0")


# ---------------------------------------------------------------------------
# Tests: Position sizing errors
# ---------------------------------------------------------------------------


def _mock_snapshot_minimal() -> MagicMock:
    """Create a minimal DataSnapshot mock with ohlcv_h4 bars."""
    snap = MagicMock()
    snap.ohlcv_h4 = _make_bars(10, Decimal("1.09200"))
    return snap


class TestPositionSizing:
    """Tests for _apply_position_sizing."""

    def test_position_sizing_success(self) -> None:
        """Successful sizing should return PositionSizeResult."""
        gen = SignalGenerator(
            strategies=[],
            position_sizer=_mock_position_sizer(5000),
            portfolio_manager=_mock_portfolio_manager(),
        )
        result = gen._apply_position_sizing(_mock_candidate(), _mock_snapshot_minimal())
        assert result is not None
        assert result.units == 5000

    def test_position_sizing_zero_units(self) -> None:
        """Zero units should be handled by caller (returns result with 0 units)."""
        gen = SignalGenerator(
            strategies=[],
            position_sizer=_mock_position_sizer(0),
            portfolio_manager=_mock_portfolio_manager(),
        )
        result = gen._apply_position_sizing(_mock_candidate(), _mock_snapshot_minimal())
        assert result is not None
        assert result.units == 0

    def test_position_sizing_exception(self) -> None:
        """Exception in sizer should return None."""
        sizer = MagicMock()
        sizer.calculate.side_effect = RuntimeError("Sizer error")
        gen = SignalGenerator(
            strategies=[],
            position_sizer=sizer,
            portfolio_manager=_mock_portfolio_manager(),
        )
        result = gen._apply_position_sizing(_mock_candidate(), _mock_snapshot_minimal())
        assert result is None


# ---------------------------------------------------------------------------
# Tests: Blocked trades
# ---------------------------------------------------------------------------


class TestBlockedTrades:
    """Tests for trade blocking via portfolio manager."""

    def test_trade_blocked_by_portfolio(self) -> None:
        """If portfolio blocks the trade, pipeline should return None."""
        pm = _mock_portfolio_manager(allowed=False)
        strategy = _mock_strategy("A", [RegimeType.TRENDING], candidate=_mock_candidate())

        gen = SignalGenerator(
            strategies=[strategy],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=pm,
        )
        snapshot = _make_snapshot(RegimeType.TRENDING)
        signals = gen.generate(snapshot)
        assert len(signals) == 0


# ---------------------------------------------------------------------------
# Tests: No active strategies
# ---------------------------------------------------------------------------


class TestNoActiveStrategies:
    """Tests for empty strategy lists."""

    def test_no_strategies_returns_empty(self) -> None:
        """Pipeline with no strategies should return empty list."""
        gen = SignalGenerator(
            strategies=[],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
        )
        snapshot = _make_snapshot(RegimeType.TRENDING)
        signals = gen.generate(snapshot)
        assert signals == []

    def test_no_matching_regime_returns_empty(self) -> None:
        """Strategies with non-matching regime filter should produce no signals."""
        strat = _mock_strategy("A", [RegimeType.VOLATILE])
        gen = SignalGenerator(
            strategies=[strat],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
        )
        snapshot = _make_snapshot(RegimeType.TRENDING)
        signals = gen.generate(snapshot)
        assert signals == []


# ---------------------------------------------------------------------------
# Tests: Calculation helpers
# ---------------------------------------------------------------------------


class TestCalculationHelpers:
    """Tests for static calculation helpers."""

    def test_calculate_rr_long(self) -> None:
        """R:R for LONG should be (TP - entry) / (entry - SL)."""
        candidate = _mock_candidate()
        candidate.direction = SignalDirection.LONG
        candidate.entry_price = Decimal("1.09000")
        candidate.stop_loss = Decimal("1.08000")
        candidate.take_profit = Decimal("1.11000")

        rr = SignalGenerator._calculate_rr(candidate)
        # reward = 1.11000 - 1.09000 = 0.02000
        # risk   = 1.09000 - 1.08000 = 0.01000
        # rr = 2.0
        assert rr == Decimal("2")

    def test_calculate_rr_short(self) -> None:
        """R:R for SHORT should be (entry - TP) / (SL - entry)."""
        candidate = _mock_candidate()
        candidate.direction = SignalDirection.SHORT
        candidate.entry_price = Decimal("1.09000")
        candidate.stop_loss = Decimal("1.10000")
        candidate.take_profit = Decimal("1.07000")

        rr = SignalGenerator._calculate_rr(candidate)
        # reward = 1.09000 - 1.07000 = 0.02000
        # risk   = 1.10000 - 1.09000 = 0.01000
        assert rr == Decimal("2")

    def test_calculate_rr_zero_risk(self) -> None:
        """Zero risk should return 0."""
        candidate = _mock_candidate()
        candidate.direction = SignalDirection.LONG
        candidate.entry_price = Decimal("1.09000")
        candidate.stop_loss = Decimal("1.09000")  # same as entry
        candidate.take_profit = Decimal("1.11000")

        rr = SignalGenerator._calculate_rr(candidate)
        assert rr == Decimal("0")

    def test_calculate_ev(self) -> None:
        """EV = confidence * rr - (1 - confidence)."""
        ev = SignalGenerator._calculate_ev(Decimal("0.60"), Decimal("2.0"))
        # 0.60 * 2.0 - 0.40 = 1.20 - 0.40 = 0.80
        assert ev == Decimal("0.80")

    def test_calculate_expiry(self) -> None:
        """Expiry should be 4 hours after timestamp."""
        ts = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)
        expiry = SignalGenerator._calculate_expiry(ts)
        assert expiry == ts + timedelta(hours=4)


# ---------------------------------------------------------------------------
# Tests: Strategy exception handling
# ---------------------------------------------------------------------------


class TestStrategyExceptionHandling:
    """Tests for exception handling in _process_strategy."""

    def test_strategy_exception_caught(self) -> None:
        """Exception in strategy.generate_signal should be caught."""
        strategy = _mock_strategy("A", [RegimeType.TRENDING])
        strategy.generate_signal.side_effect = RuntimeError("Strategy crash")

        gen = SignalGenerator(
            strategies=[strategy],
            position_sizer=_mock_position_sizer(),
            portfolio_manager=_mock_portfolio_manager(),
        )
        snapshot = _make_snapshot(RegimeType.TRENDING)
        signals = gen.generate(snapshot)
        assert signals == []
