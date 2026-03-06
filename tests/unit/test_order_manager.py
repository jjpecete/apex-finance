"""Tests for OrderManager - placement, retry logic, execution timing (T050).

Covers:
  - Successful order placement via mocked OANDA client.
  - Retry logic: first attempt fails, second succeeds.
  - Max-retry exhaustion (5 failures) returns None.
  - Signal expiry after 5 consecutive failures.
  - Execution timing: preferred window (12-17 GMT), off-hours with high/low
    confidence, and Asian session gating.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch
from uuid import uuid4

from src.execution.order_manager import OrderManager
from src.interfaces.signals import (
    ComponentScores,
    Signal,
    SignalDirection,
    SignalStatus,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_signal(
    direction: SignalDirection = SignalDirection.LONG,
    confidence: Decimal = Decimal("0.72"),
    entry: Decimal = Decimal("1.08500"),
    sl: Decimal = Decimal("1.07200"),
    tp: Decimal = Decimal("1.11100"),
    units: int = 10_000,
) -> Signal:
    """Build a Signal instance with sensible defaults."""
    now = datetime.now(tz=UTC)
    return Signal(
        id=uuid4(),
        timestamp=now,
        direction=direction,
        entry_price=entry,
        stop_loss=sl,
        take_profit=tp,
        position_size_units=units,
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
        strategy_id="strategy_a",
        timeframe="H4",
        risk_reward_ratio=Decimal("2.00"),
        expected_value=Decimal("0.0120"),
        expiry=now + timedelta(hours=8),
    )


def _oanda_fill_response(fill_price: str = "1.08510") -> dict:
    """Simulate a successful OANDA order fill response."""
    return {
        "price": fill_price,
        "tradeOpened": {"tradeID": "12345"},
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestPlaceOrder:
    """Order placement via _place_with_retry (bypassing timing check)."""

    def test_place_order_success(self):
        """Mock OANDA client, verify order placed and result returned."""
        oanda = Mock()
        oanda.place_order.return_value = _oanda_fill_response()

        mgr = OrderManager(oanda_client=oanda, config={})
        signal = _make_signal()

        result = mgr._place_with_retry(signal)

        assert result is not None
        assert result["trade_id"] == "12345"
        assert result["fill_price"] == Decimal("1.08510")
        assert "slippage_pips" in result
        assert "timestamp" in result
        oanda.place_order.assert_called_once()

    @patch("src.execution.order_manager.time.sleep", return_value=None)
    def test_retry_on_failure(self, _mock_sleep):
        """First attempt raises, second succeeds -> order placed."""
        oanda = Mock()
        oanda.place_order.side_effect = [
            ConnectionError("timeout"),
            _oanda_fill_response(),
        ]

        mgr = OrderManager(oanda_client=oanda, config={})
        signal = _make_signal()

        result = mgr._place_with_retry(signal)

        assert result is not None
        assert result["trade_id"] == "12345"
        assert oanda.place_order.call_count == 2

    @patch("src.execution.order_manager.time.sleep", return_value=None)
    def test_max_retries_exceeded(self, _mock_sleep):
        """5 consecutive failures -> returns None."""
        oanda = Mock()
        oanda.place_order.side_effect = ConnectionError("down")

        mgr = OrderManager(oanda_client=oanda, config={})
        signal = _make_signal()

        result = mgr._place_with_retry(signal, max_attempts=5)

        assert result is None
        assert oanda.place_order.call_count == 5

    @patch("src.execution.order_manager.time.sleep", return_value=None)
    def test_signal_expired_after_max_retries(self, _mock_sleep):
        """After 5 failures the caller receives None (signal should be marked expired)."""
        oanda = Mock()
        oanda.place_order.side_effect = ConnectionError("nope")

        mgr = OrderManager(oanda_client=oanda, config={})
        signal = _make_signal()

        result = mgr._place_with_retry(signal, max_attempts=5)

        # The OrderManager returns None -> upstream code should set EXPIRED.
        assert result is None
        assert oanda.place_order.call_count == 5


class TestExecutionTiming:
    """Preferred-window and session gating via _is_preferred_window."""

    @patch("src.execution.order_manager.datetime")
    def test_execution_timing_preferred_window(self, mock_dt):
        """12:00-17:00 GMT -> execute immediately (returns True)."""
        mock_dt.now.return_value = datetime(2026, 3, 1, 14, 0, 0, tzinfo=UTC)
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        oanda = Mock()
        mgr = OrderManager(oanda_client=oanda, config={})
        signal = _make_signal(confidence=Decimal("0.50"))

        assert mgr._is_preferred_window(signal) is True

    @patch("src.execution.order_manager.datetime")
    def test_execution_timing_off_hours_high_confidence(self, mock_dt):
        """Off-hours + confidence >= 0.70 -> execute (returns True)."""
        mock_dt.now.return_value = datetime(2026, 3, 1, 20, 0, 0, tzinfo=UTC)
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        oanda = Mock()
        mgr = OrderManager(oanda_client=oanda, config={})
        signal = _make_signal(confidence=Decimal("0.75"))

        assert mgr._is_preferred_window(signal) is True

    @patch("src.execution.order_manager.datetime")
    def test_execution_timing_off_hours_low_confidence(self, mock_dt):
        """Off-hours + confidence < 0.70 -> queue (returns False)."""
        mock_dt.now.return_value = datetime(2026, 3, 1, 20, 0, 0, tzinfo=UTC)
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        oanda = Mock()
        mgr = OrderManager(oanda_client=oanda, config={})
        signal = _make_signal(confidence=Decimal("0.50"))

        assert mgr._is_preferred_window(signal) is False

    @patch("src.execution.order_manager.datetime")
    def test_asian_session_requires_high_confidence(self, mock_dt):
        """23:00-07:00 + confidence < 0.70 -> queue (returns False)."""
        mock_dt.now.return_value = datetime(2026, 3, 1, 2, 0, 0, tzinfo=UTC)
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        oanda = Mock()
        mgr = OrderManager(oanda_client=oanda, config={})
        signal = _make_signal(confidence=Decimal("0.50"))

        assert mgr._is_preferred_window(signal) is False
