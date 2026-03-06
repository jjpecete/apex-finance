"""Tests for TransactionCostModel - time-based spread tiers (T074).

Covers:
  - Normal session (08:00-17:00 UTC) -> 1.0 pip spread.
  - Off-hours -> 2.5 pips spread.
  - Event spread: high impact -> 30 pips.
  - Event spread: non-high impact -> 10 pips.
  - Apply cost to LONG entry: mid + spread/2.
  - Apply cost to SHORT entry: mid - spread/2.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from src.backtest.cost_model import TransactionCostModel

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def cost_model() -> TransactionCostModel:
    return TransactionCostModel(
        normal_spread=1.0,
        off_hours_spread=2.5,
        event_spread_min=10.0,
        event_spread_max=30.0,
    )


# ---------------------------------------------------------------------------
# Spread tier tests
# ---------------------------------------------------------------------------


class TestSpreadTiers:
    def test_normal_session_spread(self, cost_model: TransactionCostModel):
        """08:00-17:00 UTC -> 1.0 pip."""
        ts = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)
        spread = cost_model.get_spread(ts)
        assert spread == Decimal("1.0")

    def test_normal_session_boundary_start(self, cost_model: TransactionCostModel):
        """08:00 UTC is within normal session."""
        ts = datetime(2026, 3, 1, 8, 0, 0, tzinfo=UTC)
        spread = cost_model.get_spread(ts)
        assert spread == Decimal("1.0")

    def test_normal_session_boundary_end(self, cost_model: TransactionCostModel):
        """16:59 UTC is within normal session, 17:00 is off-hours."""
        ts_in = datetime(2026, 3, 1, 16, 59, 0, tzinfo=UTC)
        assert cost_model.get_spread(ts_in) == Decimal("1.0")

        ts_out = datetime(2026, 3, 1, 17, 0, 0, tzinfo=UTC)
        assert cost_model.get_spread(ts_out) == Decimal("2.5")

    def test_off_hours_spread(self, cost_model: TransactionCostModel):
        """Outside 08:00-17:00 UTC -> 2.5 pips."""
        ts = datetime(2026, 3, 1, 3, 0, 0, tzinfo=UTC)
        spread = cost_model.get_spread(ts)
        assert spread == Decimal("2.5")

    def test_event_spread_high_impact(self, cost_model: TransactionCostModel):
        """High impact event -> 30 pips."""
        ts = datetime(2026, 3, 1, 14, 0, 0, tzinfo=UTC)
        spread = cost_model.get_spread(ts, is_event=True, event_impact="high")
        assert spread == Decimal("30.0")

    def test_event_spread_low_impact(self, cost_model: TransactionCostModel):
        """Non-high impact event -> 10 pips."""
        ts = datetime(2026, 3, 1, 14, 0, 0, tzinfo=UTC)
        spread = cost_model.get_spread(ts, is_event=True, event_impact="medium")
        assert spread == Decimal("10.0")


# ---------------------------------------------------------------------------
# Apply cost tests
# ---------------------------------------------------------------------------


class TestApplyCost:
    def test_apply_cost_long(self, cost_model: TransactionCostModel):
        """LONG entry = mid + spread/2."""
        ts = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)  # 1.0 pip spread
        mid_price = Decimal("1.08500")

        result = cost_model.apply_cost(mid_price, "LONG", ts)

        # spread = 1.0 pip = 0.00010; half = 0.00005
        expected = mid_price + Decimal("0.00005")
        assert result == expected

    def test_apply_cost_short(self, cost_model: TransactionCostModel):
        """SHORT entry = mid - spread/2."""
        ts = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)  # 1.0 pip spread
        mid_price = Decimal("1.08500")

        result = cost_model.apply_cost(mid_price, "SHORT", ts)

        # spread = 1.0 pip = 0.00010; half = 0.00005
        expected = mid_price - Decimal("0.00005")
        assert result == expected

    def test_apply_cost_buy_alias(self, cost_model: TransactionCostModel):
        """BUY is treated the same as LONG."""
        ts = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)
        mid_price = Decimal("1.08500")

        long_result = cost_model.apply_cost(mid_price, "LONG", ts)
        buy_result = cost_model.apply_cost(mid_price, "BUY", ts)

        assert long_result == buy_result
