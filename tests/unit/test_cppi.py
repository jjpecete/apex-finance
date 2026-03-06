"""Tests for CPPIManager - graduated drawdown control (T058).

Covers:
  - No drawdown -> 1.0x multiplier (full capacity).
  - Level 1: 3-5% DD -> 0.75x.
  - Level 2: 5-10% DD -> 0.50x.
  - Level 3: 10-15% DD -> 0.25x.
  - Halt: >= 15% DD -> 0.0x.
  - should_halt detection.
  - Cushion calculation (equity - floor).
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.config.settings import RiskConfig
from src.risk.cppi import CPPIManager

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def risk_config() -> RiskConfig:
    return RiskConfig()


@pytest.fixture()
def cppi(risk_config: RiskConfig) -> CPPIManager:
    return CPPIManager(config=risk_config)


# ---------------------------------------------------------------------------
# Multiplier tests
# ---------------------------------------------------------------------------


class TestCPPIMultiplier:
    def test_no_drawdown_full_capacity(self, cppi: CPPIManager):
        """0% drawdown -> 1.0x multiplier."""
        assert cppi.get_multiplier(Decimal("0")) == Decimal("1")

    def test_level1_drawdown(self, cppi: CPPIManager):
        """3-5% drawdown -> 0.75x multiplier."""
        assert cppi.get_multiplier(Decimal("0.03")) == Decimal("0.75")
        assert cppi.get_multiplier(Decimal("0.04")) == Decimal("0.75")
        # Just below 5% still in level 1
        assert cppi.get_multiplier(Decimal("0.049")) == Decimal("0.75")

    def test_level2_drawdown(self, cppi: CPPIManager):
        """5-10% drawdown -> 0.50x multiplier."""
        assert cppi.get_multiplier(Decimal("0.05")) == Decimal("0.50")
        assert cppi.get_multiplier(Decimal("0.07")) == Decimal("0.50")
        assert cppi.get_multiplier(Decimal("0.099")) == Decimal("0.50")

    def test_level3_drawdown(self, cppi: CPPIManager):
        """10-15% drawdown -> 0.25x multiplier."""
        assert cppi.get_multiplier(Decimal("0.10")) == Decimal("0.25")
        assert cppi.get_multiplier(Decimal("0.12")) == Decimal("0.25")
        assert cppi.get_multiplier(Decimal("0.149")) == Decimal("0.25")

    def test_halt_at_15_pct(self, cppi: CPPIManager):
        """>= 15% drawdown -> 0.0x multiplier (halt)."""
        assert cppi.get_multiplier(Decimal("0.15")) == Decimal("0")
        assert cppi.get_multiplier(Decimal("0.20")) == Decimal("0")


# ---------------------------------------------------------------------------
# Halt detection
# ---------------------------------------------------------------------------


class TestShouldHalt:
    def test_should_halt(self, cppi: CPPIManager):
        """Verify should_halt returns True when at or beyond halt threshold."""
        assert cppi.should_halt(Decimal("0.10")) is False
        assert cppi.should_halt(Decimal("0.14")) is False
        assert cppi.should_halt(Decimal("0.15")) is True
        assert cppi.should_halt(Decimal("0.25")) is True


# ---------------------------------------------------------------------------
# Cushion and floor
# ---------------------------------------------------------------------------


class TestCushionCalculation:
    def test_cushion_calculation(self, cppi: CPPIManager):
        """cushion = equity - floor. Floor = peak * (1 - halt_dd)."""
        peak = Decimal("100000")
        floor = cppi.get_floor(peak)

        # halt_dd = 0.15 -> floor = 100000 * 0.85 = 85000
        assert floor == Decimal("85000.00")

        current_equity = Decimal("92000")
        cushion = cppi.get_cushion(current_equity, floor)

        # 92000 - 85000 = 7000
        assert cushion == Decimal("7000")

    def test_cushion_at_floor(self, cppi: CPPIManager):
        """When equity equals the floor, cushion should be 0."""
        peak = Decimal("100000")
        floor = cppi.get_floor(peak)
        cushion = cppi.get_cushion(floor, floor)

        assert cushion == Decimal("0")

    def test_cushion_below_floor(self, cppi: CPPIManager):
        """When equity is below the floor, cushion is clamped to 0."""
        peak = Decimal("100000")
        floor = cppi.get_floor(peak)
        cushion = cppi.get_cushion(Decimal("80000"), floor)

        assert cushion == Decimal("0")
