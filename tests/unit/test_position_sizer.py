"""Tests for 6-layer PositionSizer + carry overlay (T057, T060, T113).

Covers:
  - Layer 1: strategy volatility target sizing.
  - Layer 2: equal risk contribution (risk parity).
  - Layer 3: portfolio volatility scaling to 10% annualised.
  - Layer 4: dynamic fractional Kelly in [0.25, 0.50].
  - Layer 5: CPPI drawdown multiplier (no DD and 3% DD).
  - Layer 6: correlation circuit breaker reduction.
  - Hard cap: 1.5% per trade, 3% aggregate.
  - Carry overlay: aligned and opposing directions.
  - Zero-position discard when units round to 0.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from src.config.settings import RiskConfig
from src.interfaces.signals import (
    ComponentScores,
    Signal,
    SignalDirection,
    SignalStatus,
)
from src.risk.position_sizer import PositionSizer

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_signal(
    direction: SignalDirection = SignalDirection.LONG,
    confidence: Decimal = Decimal("0.72"),
    strategy_id: str = "strategy_a",
    entry_price: Decimal = Decimal("1.08500"),
) -> Signal:
    now = datetime.now(tz=UTC)
    return Signal(
        id=uuid4(),
        timestamp=now,
        direction=direction,
        entry_price=entry_price,
        stop_loss=Decimal("1.07200"),
        take_profit=Decimal("1.11100"),
        position_size_units=10_000,
        position_size_pct=Decimal("0.015"),
        confidence=confidence,
        regime="trending",
        status=SignalStatus.GENERATED,
        component_scores=ComponentScores(
            technical=Decimal("0.75"),
            macro=Decimal("0.60"),
            sentiment=Decimal("0.55"),
            cross_asset=Decimal("0.65"),
            meta_label=Decimal("0.70"),
            llm_modulation=Decimal("0.05"),
        ),
        strategy_id=strategy_id,
        timeframe="H4",
        risk_reward_ratio=Decimal("2.00"),
        expected_value=Decimal("0.0120"),
        expiry=now + timedelta(hours=8),
    )


def _make_portfolio(
    balance: Decimal = Decimal("50000"),
    drawdown_pct: Decimal = Decimal("0"),
    cppi_multiplier: Decimal = Decimal("1"),
    aggregate_risk_pct: Decimal = Decimal("0"),
) -> MagicMock:
    """Build a PortfolioSnapshot-like mock."""
    ps = MagicMock()
    ps.balance = balance
    ps.nav = balance
    ps.unrealized_pl = Decimal("0")
    ps.drawdown_pct = drawdown_pct
    ps.max_drawdown_pct = drawdown_pct
    ps.open_trade_count = 0
    ps.cppi_multiplier = cppi_multiplier
    ps.aggregate_risk_pct = aggregate_risk_pct
    ps.peak_equity = balance
    return ps


@pytest.fixture()
def risk_config() -> RiskConfig:
    return RiskConfig()


@pytest.fixture()
def sizer() -> PositionSizer:
    return PositionSizer()


# ---------------------------------------------------------------------------
# Layer 1: Strategy volatility target
# ---------------------------------------------------------------------------


class TestLayer1VolTarget:
    def test_layer1_vol_target(self, sizer: PositionSizer, risk_config: RiskConfig):
        """Strategy A vol target 4%, instrument vol 8% -> units = (0.04/0.08)*50000 = 25000."""
        signal = _make_signal(strategy_id="strategy_a")
        capital = Decimal("50000")
        instrument_vol = Decimal("0.08")

        units = sizer._layer1_vol_target(signal, risk_config, capital, instrument_vol)

        expected = (Decimal("0.04") / Decimal("0.08")) * Decimal("50000")
        assert units == expected


# ---------------------------------------------------------------------------
# Layer 2: Equal Risk Contribution
# ---------------------------------------------------------------------------


class TestLayer2ERC:
    def test_layer2_erc(self, sizer: PositionSizer, risk_config: RiskConfig):
        """With 2 strategies, ERC scale = 1/2 -> units halved."""
        units = Decimal("25000")
        strategy_returns = {
            "strategy_a": [0.01, -0.005, 0.003] * 10,
            "strategy_b": [0.008, -0.003, 0.005] * 10,
        }

        result = sizer._layer2_erc(units, risk_config, strategy_returns)

        # With 2 strategies, erc_scale = 0.5
        expected = units * Decimal("0.5")
        assert result == expected


# ---------------------------------------------------------------------------
# Layer 3: Portfolio volatility target
# ---------------------------------------------------------------------------


class TestLayer3PortfolioVol:
    def test_layer3_portfolio_vol(self, sizer: PositionSizer, risk_config: RiskConfig):
        """Scale to 10% annualised: if instrument vol is 20%, scale = 0.5."""
        portfolio = _make_portfolio(balance=Decimal("50000"))
        units = Decimal("25000")
        instrument_vol = Decimal("0.20")  # 20%

        result = sizer._layer3_portfolio_vol(units, portfolio, risk_config, instrument_vol)

        # portfolio_vol_target=0.10, instrument_vol=0.20 -> scale=0.50
        expected = units * Decimal("0.5")
        assert result == expected


# ---------------------------------------------------------------------------
# Layer 4: Dynamic fractional Kelly
# ---------------------------------------------------------------------------


class TestLayer4Kelly:
    def test_layer4_kelly(self, sizer: PositionSizer, risk_config: RiskConfig):
        """Kelly fraction in [0.25, 0.50] -> verify calculation."""
        units = Decimal("10000")
        confidence = Decimal("0.72")

        # With no trailing_edge_ratio -> kelly_fraction = kelly_min = 0.25
        result = sizer._layer4_kelly(units, confidence, risk_config)

        # f* = 0.25 * (2 * 0.72 - 1) = 0.25 * 0.44 = 0.11
        kelly_f = Decimal("0.25") * (Decimal("2") * confidence - Decimal("1"))
        expected = units * kelly_f
        assert result == expected
        # Kelly fraction should produce a value between kelly_min and kelly_max range
        assert Decimal("0") < kelly_f < Decimal("1")


# ---------------------------------------------------------------------------
# Layer 5: CPPI graduated drawdown
# ---------------------------------------------------------------------------


class TestLayer5CPPI:
    def test_layer5_cppi_no_drawdown(self, sizer: PositionSizer):
        """No drawdown -> cppi_multiplier = 1.0 -> units unchanged."""
        portfolio = _make_portfolio(cppi_multiplier=Decimal("1.0"))
        units = Decimal("10000")

        result = sizer._layer5_cppi(units, portfolio)

        assert result == units

    def test_layer5_cppi_3pct_drawdown(self, sizer: PositionSizer):
        """3% drawdown -> cppi_multiplier = 0.75 -> units * 0.75."""
        portfolio = _make_portfolio(
            drawdown_pct=Decimal("0.03"),
            cppi_multiplier=Decimal("0.75"),
        )
        units = Decimal("10000")

        result = sizer._layer5_cppi(units, portfolio)

        assert result == Decimal("7500")


# ---------------------------------------------------------------------------
# Layer 6: Correlation circuit breaker
# ---------------------------------------------------------------------------


class TestLayer6Correlation:
    def test_layer6_correlation(self, sizer: PositionSizer):
        """High correlation between strategies -> 30% reduction (factor=0.70)."""
        units = Decimal("10000")

        # Build highly correlated returns (same series)
        base = [0.01, -0.005, 0.008, -0.003, 0.006] * 10
        strategy_returns = {
            "strategy_a": base,
            "strategy_b": base,  # identical -> correlation = 1.0
        }

        with patch("src.risk.correlation.CorrelationBreaker.get_reduction_factor") as mock_factor:
            mock_factor.return_value = Decimal("0.70")
            result = sizer._layer6_correlation(units, strategy_returns)

        assert result == Decimal("7000")


# ---------------------------------------------------------------------------
# Hard cap
# ---------------------------------------------------------------------------


class TestHardCap:
    def test_hard_cap_1_5_pct(self, sizer: PositionSizer, risk_config: RiskConfig):
        """Position never exceeds 1.5% of capital."""
        portfolio = _make_portfolio(balance=Decimal("50000"))
        # 1.5% of 50000 = 750 units (since risk_per_unit ~= 1)
        units = Decimal("100000")  # Way over the cap

        result = sizer._hard_cap(units, portfolio, risk_config)

        max_per_trade = Decimal("0.015") * Decimal("50000")
        assert result <= max_per_trade

    def test_aggregate_risk_3_pct(self, sizer: PositionSizer, risk_config: RiskConfig):
        """Total open risk <= 3%. If existing risk is 2%, new max is 1%."""
        portfolio = _make_portfolio(
            balance=Decimal("50000"),
            aggregate_risk_pct=Decimal("0.02"),  # 2% used
        )
        units = Decimal("1000")  # Exceeds remaining 1% headroom

        result = sizer._hard_cap(units, portfolio, risk_config)

        # max_aggregate=3%, existing=2% -> remaining = 1% * 50000 = 500
        max_new_risk = (Decimal("0.03") - Decimal("0.02")) * Decimal("50000")
        assert result <= max_new_risk


# ---------------------------------------------------------------------------
# Carry overlay
# ---------------------------------------------------------------------------


class TestCarryOverlay:
    def test_carry_overlay_aligned(self, sizer: PositionSizer, risk_config: RiskConfig):
        """fed > ecb + SHORT EUR/USD -> carry aligned -> 1.20x boost."""
        signal = _make_signal(direction=SignalDirection.SHORT)
        units = Decimal("10000")
        carry_data = {"fed_rate": 5.25, "ecb_rate": 4.00}

        result = sizer._carry_overlay(units, signal, risk_config, carry_data)

        assert result == Decimal("10000") * Decimal("1.20")

    def test_carry_overlay_opposing(self, sizer: PositionSizer, risk_config: RiskConfig):
        """fed > ecb + LONG EUR/USD -> carry opposes -> 0.80x reduction."""
        signal = _make_signal(direction=SignalDirection.LONG)
        units = Decimal("10000")
        carry_data = {"fed_rate": 5.25, "ecb_rate": 4.00}

        result = sizer._carry_overlay(units, signal, risk_config, carry_data)

        assert result == Decimal("10000") * Decimal("0.80")


# ---------------------------------------------------------------------------
# Zero-position discard
# ---------------------------------------------------------------------------


class TestZeroPosition:
    def test_zero_position_discarded(self, sizer: PositionSizer, risk_config: RiskConfig):
        """When units round to 0, result.units should be 0."""
        signal = _make_signal(confidence=Decimal("0.72"))
        portfolio = _make_portfolio(
            balance=Decimal("50000"),
            cppi_multiplier=Decimal("0"),  # CPPI halt
        )

        result = sizer.calculate(
            signal=signal,
            portfolio_state=portfolio,
            config=risk_config,
            instrument_vol=Decimal("0.08"),
        )

        assert result.units == 0
