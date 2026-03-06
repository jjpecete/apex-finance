"""Transaction cost model for backtesting."""
from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from datetime import datetime

logger = structlog.get_logger(__name__)


class TransactionCostModel:
    """Time-of-day based transaction cost model.

    Spread tiers (Constitution Principle VI):
    - Normal session: 1.0 pip
    - Off-hours: 2.5 pips
    - Post-event: 10-30 pips (configurable)
    """

    def __init__(self, normal_spread: float = 1.0, off_hours_spread: float = 2.5,
                 event_spread_min: float = 10.0, event_spread_max: float = 30.0):
        self.normal_spread = Decimal(str(normal_spread))
        self.off_hours_spread = Decimal(str(off_hours_spread))
        self.event_spread_min = Decimal(str(event_spread_min))
        self.event_spread_max = Decimal(str(event_spread_max))

    def get_spread(self, timestamp: datetime, is_event: bool = False,
                   event_impact: str = "high") -> Decimal:
        """Get spread in pips based on time and event status."""
        if is_event:
            if event_impact == "high":
                return self.event_spread_max
            return self.event_spread_min

        hour = timestamp.hour
        # Normal: 08:00-17:00 UTC (London + early NY)
        if 8 <= hour < 17:
            return self.normal_spread
        # Off-hours: everything else
        return self.off_hours_spread

    def apply_cost(self, entry_price: Decimal, direction: str,
                   timestamp: datetime, is_event: bool = False) -> Decimal:
        """Apply spread cost to entry price.

        For LONG: entry = ask = mid + spread/2
        For SHORT: entry = bid = mid - spread/2
        """
        spread = self.get_spread(timestamp, is_event)
        spread_price = spread * Decimal("0.00010")  # 1 pip = 0.00010

        if direction == "BUY" or direction == "LONG":
            return entry_price + spread_price / 2
        else:
            return entry_price - spread_price / 2

    def total_cost_pips(self, timestamp: datetime, is_event: bool = False) -> Decimal:
        """Get total round-trip cost in pips (spread on entry + exit)."""
        spread = self.get_spread(timestamp, is_event)
        return spread  # Single spread cost (entry side)
