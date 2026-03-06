"""Integration tests for the execution pipeline: OrderManager + TradeTracker (T052).

Tests the flow from signal approval through order placement to trade tracking,
with OANDA interactions fully mocked.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from src.execution.order_manager import OrderManager
from src.execution.trade_tracker import TradeTracker
from src.interfaces.signals import SignalDirection, SignalStatus

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_signal(
    direction: SignalDirection = SignalDirection.LONG,
    confidence: Decimal = Decimal("0.75"),
    entry_price: Decimal = Decimal("1.08500"),
    stop_loss: Decimal = Decimal("1.07200"),
    take_profit: Decimal = Decimal("1.11100"),
    units: int = 10_000,
) -> MagicMock:
    """Create a mock Signal object with the given parameters."""
    signal = MagicMock()
    signal.id = "test-signal-001"
    signal.direction = direction
    signal.confidence = confidence
    signal.entry_price = entry_price
    signal.stop_loss = stop_loss
    signal.take_profit = take_profit
    signal.position_size_units = units
    signal.status = SignalStatus.APPROVED
    signal.timestamp = datetime.now(UTC)
    return signal


def _make_oanda_trade(
    trade_id: str = "6790",
    instrument: str = "EUR_USD",
    units: str = "10000",
    price: str = "1.08550",
    unrealized_pl: str = "25.50",
    state: str = "OPEN",
) -> dict:
    """Create a mock OANDA trade dict."""
    return {
        "id": trade_id,
        "instrument": instrument,
        "currentUnits": units,
        "price": price,
        "unrealizedPL": unrealized_pl,
        "state": state,
        "openTime": "2026-03-01T12:00:00.000000000Z",
        "stopLossOrder": {"price": "1.07200"},
        "takeProfitOrder": {"price": "1.11100"},
    }


# ---------------------------------------------------------------------------
# OrderManager tests
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestOrderManagerExecuteSignal:
    """Tests for OrderManager.execute_signal."""

    @patch("src.execution.order_manager.datetime")
    def test_execute_signal_preferred_window(
        self, mock_dt: MagicMock
    ) -> None:
        """Signal executed during preferred window (12-17 GMT) should place order."""
        # Set current time to 14:00 UTC (preferred window)
        mock_now = datetime(2026, 3, 1, 14, 0, 0, tzinfo=UTC)
        mock_dt.now.return_value = mock_now
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        mock_oanda = MagicMock()
        mock_oanda.place_order.return_value = {
            "price": "1.08550",
            "tradeOpened": {"tradeID": "6790"},
        }

        manager = OrderManager(mock_oanda, config={})
        signal = _make_signal()

        result = manager.execute_signal(signal)

        assert result is not None
        assert result["trade_id"] == "6790"
        assert result["fill_price"] == Decimal("1.08550")
        mock_oanda.place_order.assert_called_once()

    @patch("src.execution.order_manager.datetime")
    def test_execute_signal_high_confidence_anytime(
        self, mock_dt: MagicMock
    ) -> None:
        """High confidence signals (>= 0.70) should execute anytime."""
        # Set current time to 20:00 UTC (outside preferred, but high confidence)
        mock_now = datetime(2026, 3, 1, 20, 0, 0, tzinfo=UTC)
        mock_dt.now.return_value = mock_now
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        mock_oanda = MagicMock()
        mock_oanda.place_order.return_value = {
            "price": "1.08550",
            "tradeOpened": {"tradeID": "6791"},
        }

        manager = OrderManager(mock_oanda, config={})
        signal = _make_signal(confidence=Decimal("0.80"))

        result = manager.execute_signal(signal)

        assert result is not None
        assert result["trade_id"] == "6791"

    @patch("src.execution.order_manager.datetime")
    def test_execute_signal_queued_off_hours_low_confidence(
        self, mock_dt: MagicMock
    ) -> None:
        """Low confidence signal in Asian session should be queued, not executed."""
        # Set current time to 03:00 UTC (Asian session)
        mock_now = datetime(2026, 3, 1, 3, 0, 0, tzinfo=UTC)
        mock_dt.now.return_value = mock_now
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        mock_oanda = MagicMock()
        manager = OrderManager(mock_oanda, config={})
        signal = _make_signal(confidence=Decimal("0.55"))

        result = manager.execute_signal(signal)

        assert result is None
        mock_oanda.place_order.assert_not_called()
        assert len(manager._retry_queue) == 1

    @patch("src.execution.order_manager.time.sleep")
    @patch("src.execution.order_manager.datetime")
    def test_execute_signal_retry_on_failure(
        self, mock_dt: MagicMock, mock_sleep: MagicMock
    ) -> None:
        """Order placement that fails once should retry and succeed."""
        mock_now = datetime(2026, 3, 1, 14, 0, 0, tzinfo=UTC)
        mock_dt.now.return_value = mock_now
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        mock_oanda = MagicMock()
        mock_oanda.place_order.side_effect = [
            Exception("Transient error"),
            {
                "price": "1.08560",
                "tradeOpened": {"tradeID": "6792"},
            },
        ]

        manager = OrderManager(mock_oanda, config={})
        signal = _make_signal()

        result = manager.execute_signal(signal)

        assert result is not None
        assert result["trade_id"] == "6792"
        assert mock_oanda.place_order.call_count == 2
        mock_sleep.assert_called()

    @patch("src.execution.order_manager.time.sleep")
    @patch("src.execution.order_manager.datetime")
    def test_execute_signal_exhausts_retries(
        self, mock_dt: MagicMock, mock_sleep: MagicMock
    ) -> None:
        """Order that fails all retries should return None."""
        mock_now = datetime(2026, 3, 1, 14, 0, 0, tzinfo=UTC)
        mock_dt.now.return_value = mock_now
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        mock_oanda = MagicMock()
        mock_oanda.place_order.side_effect = Exception("Persistent error")

        manager = OrderManager(mock_oanda, config={})
        signal = _make_signal()

        result = manager.execute_signal(signal)

        assert result is None
        assert mock_oanda.place_order.call_count == 5

    @patch("src.execution.order_manager.datetime")
    def test_execute_short_signal_negative_units(
        self, mock_dt: MagicMock
    ) -> None:
        """SHORT signals should pass negative units to OANDA."""
        mock_now = datetime(2026, 3, 1, 14, 0, 0, tzinfo=UTC)
        mock_dt.now.return_value = mock_now
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        mock_oanda = MagicMock()
        mock_oanda.place_order.return_value = {
            "price": "1.08450",
            "tradeOpened": {"tradeID": "6793"},
        }

        manager = OrderManager(mock_oanda, config={})
        signal = _make_signal(direction=SignalDirection.SHORT)

        result = manager.execute_signal(signal)

        assert result is not None
        # Verify negative units were passed
        call_kwargs = mock_oanda.place_order.call_args
        passed_units = call_kwargs.kwargs.get("units") or call_kwargs[1].get("units")
        if passed_units is None:
            passed_units = call_kwargs[0][1] if len(call_kwargs[0]) > 1 else None
        assert passed_units is not None
        assert passed_units < 0, "SHORT orders should have negative units"


# ---------------------------------------------------------------------------
# TradeTracker tests
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestTradeTracker:
    """Tests for TradeTracker with mocked OANDA."""

    def test_get_open_trades(self) -> None:
        """get_open_trades should format OANDA trades to internal format."""
        mock_oanda = MagicMock()
        mock_oanda.get_open_trades.return_value = [
            _make_oanda_trade("6790", units="10000", price="1.08550"),
            _make_oanda_trade("6791", units="-5000", price="1.09100"),
        ]

        tracker = TradeTracker(mock_oanda, db_session_factory=MagicMock())
        trades = tracker.get_open_trades()

        assert len(trades) == 2
        assert trades[0]["id"] == "6790"
        assert trades[0]["direction"] == "BUY"
        assert trades[0]["entry_price"] == Decimal("1.08550")
        assert trades[0]["current_units"] == 10000
        assert trades[1]["direction"] == "SELL"
        assert trades[1]["current_units"] == 5000

    def test_get_trade_found(self) -> None:
        """get_trade should return formatted trade when found."""
        mock_oanda = MagicMock()
        mock_oanda.get_open_trades.return_value = [
            _make_oanda_trade("6790"),
            _make_oanda_trade("6791"),
        ]

        tracker = TradeTracker(mock_oanda, db_session_factory=MagicMock())
        trade = tracker.get_trade("6790")

        assert trade is not None
        assert trade["id"] == "6790"

    def test_get_trade_not_found(self) -> None:
        """get_trade should return None when trade ID not found."""
        mock_oanda = MagicMock()
        mock_oanda.get_open_trades.return_value = [
            _make_oanda_trade("6790"),
        ]

        tracker = TradeTracker(mock_oanda, db_session_factory=MagicMock())
        trade = tracker.get_trade("9999")

        assert trade is None

    def test_close_trade(self) -> None:
        """close_trade should delegate to OANDA client."""
        mock_oanda = MagicMock()
        close_result = {"orderFillTransaction": {"pl": "50.0000"}}
        mock_oanda.close_trade.return_value = close_result

        tracker = TradeTracker(mock_oanda, db_session_factory=MagicMock())
        result = tracker.close_trade("6790")

        assert result == close_result
        mock_oanda.close_trade.assert_called_once_with("6790", units=None)

    def test_close_trade_partial(self) -> None:
        """close_trade with units should pass them to OANDA."""
        mock_oanda = MagicMock()
        mock_oanda.close_trade.return_value = {"orderFillTransaction": {}}

        tracker = TradeTracker(mock_oanda, db_session_factory=MagicMock())
        tracker.close_trade("6790", units=5000)

        mock_oanda.close_trade.assert_called_once_with("6790", units=5000)

    def test_calculate_pnl_long(self) -> None:
        """P&L for a winning LONG trade should be positive."""
        tracker = TradeTracker(MagicMock(), db_session_factory=MagicMock())

        pnl = tracker.calculate_pnl(
            entry_price=Decimal("1.08500"),
            exit_price=Decimal("1.09000"),
            direction="BUY",
            units=10_000,
        )

        # 50 pips * 10000 * 0.0001 = $50
        assert pnl["pnl_pips"] == Decimal("50.0000")
        assert pnl["pnl_usd"] == Decimal("50.0000")

    def test_calculate_pnl_short(self) -> None:
        """P&L for a winning SHORT trade should be positive."""
        tracker = TradeTracker(MagicMock(), db_session_factory=MagicMock())

        pnl = tracker.calculate_pnl(
            entry_price=Decimal("1.09000"),
            exit_price=Decimal("1.08500"),
            direction="SELL",
            units=10_000,
        )

        assert pnl["pnl_pips"] == Decimal("50.0000")
        assert pnl["pnl_usd"] == Decimal("50.0000")

    def test_calculate_pnl_loss(self) -> None:
        """P&L for a losing LONG trade should be negative."""
        tracker = TradeTracker(MagicMock(), db_session_factory=MagicMock())

        pnl = tracker.calculate_pnl(
            entry_price=Decimal("1.08500"),
            exit_price=Decimal("1.08000"),
            direction="BUY",
            units=10_000,
        )

        assert pnl["pnl_pips"] == Decimal("-50.0000")
        assert pnl["pnl_usd"] == Decimal("-50.0000")


# ---------------------------------------------------------------------------
# End-to-end: Signal approval -> Order -> Tracking
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestExecutionPipelineEndToEnd:
    """End-to-end test: approved signal flows through order placement to tracking."""

    @patch("src.execution.order_manager.datetime")
    def test_full_execution_flow(self, mock_dt: MagicMock) -> None:
        """Signal approved -> OrderManager places order -> TradeTracker monitors."""
        mock_now = datetime(2026, 3, 1, 14, 0, 0, tzinfo=UTC)
        mock_dt.now.return_value = mock_now
        mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)

        mock_oanda = MagicMock()

        # Step 1: OrderManager places the order
        mock_oanda.place_order.return_value = {
            "price": "1.08550",
            "tradeOpened": {"tradeID": "6790"},
        }

        manager = OrderManager(mock_oanda, config={})
        signal = _make_signal()
        execution_result = manager.execute_signal(signal)

        assert execution_result is not None
        trade_id = execution_result["trade_id"]
        assert trade_id == "6790"

        # Step 2: TradeTracker monitors the trade
        mock_oanda.get_open_trades.return_value = [
            _make_oanda_trade(trade_id, state="OPEN"),
        ]

        tracker = TradeTracker(mock_oanda, db_session_factory=MagicMock())
        open_trades = tracker.get_open_trades()

        assert len(open_trades) == 1
        assert open_trades[0]["id"] == trade_id
        assert open_trades[0]["status"] == "open"

        # Step 3: Close the trade
        mock_oanda.close_trade.return_value = {
            "orderFillTransaction": {
                "pl": "35.0000",
                "price": "1.08900",
            },
        }

        close_result = tracker.close_trade(trade_id)
        assert "orderFillTransaction" in close_result

        # Step 4: Verify P&L
        pnl = tracker.calculate_pnl(
            entry_price=Decimal("1.08550"),
            exit_price=Decimal("1.08900"),
            direction="BUY",
            units=10_000,
        )
        assert pnl["pnl_pips"] > Decimal("0")
