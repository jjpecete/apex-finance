"""Tests for TradeTracker - trade formatting and P&L calculations (T051).

Covers:
  - _format_trade: positive units -> BUY, negative units -> SELL.
  - calculate_pnl: long profit, short profit, loss, and USD conversion.
"""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import Mock

import pytest

from src.execution.trade_tracker import TradeTracker

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def tracker() -> TradeTracker:
    """TradeTracker with mocked dependencies."""
    oanda = Mock()
    db_session_factory = Mock()
    return TradeTracker(oanda_client=oanda, db_session_factory=db_session_factory)


def _oanda_trade(units: str, price: str = "1.08500", trade_id: str = "100") -> dict:
    """Build a minimal OANDA trade dict."""
    return {
        "id": trade_id,
        "instrument": "EUR_USD",
        "currentUnits": units,
        "price": price,
        "unrealizedPL": "25.50",
        "state": "OPEN",
        "openTime": "2026-03-01T14:00:00Z",
        "stopLossOrder": {"price": "1.07200"},
        "takeProfitOrder": {"price": "1.11100"},
    }


# ---------------------------------------------------------------------------
# Format trade tests
# ---------------------------------------------------------------------------


class TestFormatTrade:
    def test_format_trade_long(self, tracker: TradeTracker):
        """Positive units -> BUY direction."""
        raw = _oanda_trade(units="10000")
        result = tracker._format_trade(raw)

        assert result["direction"] == "BUY"
        assert result["current_units"] == 10_000
        assert result["entry_price"] == Decimal("1.08500")
        assert result["pair"] == "EUR_USD"
        assert result["status"] == "open"

    def test_format_trade_short(self, tracker: TradeTracker):
        """Negative units -> SELL direction."""
        raw = _oanda_trade(units="-5000")
        result = tracker._format_trade(raw)

        assert result["direction"] == "SELL"
        assert result["current_units"] == 5_000


# ---------------------------------------------------------------------------
# P&L calculation tests
# ---------------------------------------------------------------------------


class TestPnlCalculation:
    def test_pnl_calculation_long_profit(self, tracker: TradeTracker):
        """BUY: (exit - entry) * 10000 => positive pips."""
        result = tracker.calculate_pnl(
            entry_price=Decimal("1.08500"),
            exit_price=Decimal("1.08550"),
            direction="BUY",
            units=10_000,
        )

        # (1.08550 - 1.08500) * 10000 = 5.0 pips (1 pip = 0.0001 for EUR/USD)
        assert result["pnl_pips"] == Decimal("5.0000")

    def test_pnl_calculation_short_profit(self, tracker: TradeTracker):
        """SELL: (entry - exit) * 10000 => positive pips."""
        result = tracker.calculate_pnl(
            entry_price=Decimal("1.09000"),
            exit_price=Decimal("1.08950"),
            direction="SELL",
            units=10_000,
        )

        # (1.09000 - 1.08950) * 10000 = 5.0 pips
        assert result["pnl_pips"] == Decimal("5.0000")

    def test_pnl_calculation_loss(self, tracker: TradeTracker):
        """Verify negative P&L when the trade moves against direction."""
        result = tracker.calculate_pnl(
            entry_price=Decimal("1.09000"),
            exit_price=Decimal("1.08950"),
            direction="BUY",
            units=10_000,
        )

        # BUY: (1.08950 - 1.09000) * 10000 = -5.0 pips
        assert result["pnl_pips"] == Decimal("-5.0000")
        assert result["pnl_pips"] < 0

    def test_pnl_usd_calculation(self, tracker: TradeTracker):
        """pnl_usd = pnl_pips * units * 0.0001."""
        result = tracker.calculate_pnl(
            entry_price=Decimal("1.08500"),
            exit_price=Decimal("1.08550"),
            direction="BUY",
            units=10_000,
        )

        # pnl_pips = 5.0, pnl_usd = 5.0 * 10000 * 0.0001 = 5.0
        expected_usd = Decimal("5.0000") * 10_000 * Decimal("0.0001")
        assert result["pnl_usd"] == expected_usd
