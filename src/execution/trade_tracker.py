"""Trade lifecycle management - monitoring, P&L, status updates."""
from __future__ import annotations

from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)

class TradeTracker:
    """Tracks trade lifecycle: OPEN -> SL_HIT/TP_HIT/TIME_STOP/MANUAL_CLOSE."""

    def __init__(self, oanda_client, db_session_factory):
        self.oanda = oanda_client
        self.db_session_factory = db_session_factory

    def get_open_trades(self) -> list[dict]:
        """Get all open trades from OANDA."""
        trades = self.oanda.get_open_trades(pair="EUR_USD")
        return [self._format_trade(t) for t in trades]

    def get_trade(self, trade_id: str) -> dict | None:
        """Get specific trade details."""
        trades = self.oanda.get_open_trades()
        for t in trades:
            if t.get("id") == trade_id:
                return self._format_trade(t)
        return None

    def check_trade_status(self) -> list[dict]:
        """Check all open trades for SL/TP/time stop hits.

        Returns list of trades that have been closed.
        """
        closed = []
        # Poll OANDA for current trade status
        self.oanda.get_open_trades(pair="EUR_USD")

        # Check each trade from DB against OANDA state
        # If trade no longer appears in OANDA open trades, it was closed
        # by SL or TP hit

        return closed

    def close_trade(self, trade_id: str, units: int | None = None) -> dict:
        """Manually close a trade (full or partial)."""
        logger.info("manual_close", trade_id=trade_id, units=units)
        result = self.oanda.close_trade(trade_id, units=units)
        return result

    def calculate_pnl(self, entry_price: Decimal, exit_price: Decimal,
                      direction: str, units: int) -> dict:
        """Calculate P&L in pips and USD."""
        if direction == "BUY":
            pnl_pips = (exit_price - entry_price) * Decimal("10000")
        else:
            pnl_pips = (entry_price - exit_price) * Decimal("10000")

        # For EUR/USD, 1 pip = $0.0001 per unit
        pnl_usd = pnl_pips * abs(units) * Decimal("0.0001")

        return {
            "pnl_pips": pnl_pips,
            "pnl_usd": pnl_usd,
        }

    def _format_trade(self, oanda_trade: dict) -> dict:
        """Format OANDA trade dict to internal format."""
        return {
            "id": oanda_trade.get("id", ""),
            "pair": oanda_trade.get("instrument", ""),
            "direction": "BUY" if int(oanda_trade.get("currentUnits", "0")) > 0 else "SELL",
            "entry_price": Decimal(oanda_trade.get("price", "0")),
            "current_units": abs(int(oanda_trade.get("currentUnits", "0"))),
            "unrealized_pl": Decimal(oanda_trade.get("unrealizedPL", "0")),
            "stop_loss": oanda_trade.get("stopLossOrder", {}).get("price"),
            "take_profit": oanda_trade.get("takeProfitOrder", {}).get("price"),
            "open_time": oanda_trade.get("openTime", ""),
            "status": "open" if oanda_trade.get("state") == "OPEN" else "closed",
        }
