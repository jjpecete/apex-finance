"""Triple-barrier labeling for meta-labeling."""
from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    import pandas as pd

logger = structlog.get_logger(__name__)

class TripleBarrierLabeler:
    """Label trades based on which barrier is hit first.

    Three barriers:
    - Upper: Take-profit at tp_multiplier * ATR
    - Lower: Stop-loss at sl_multiplier * ATR
    - Vertical: Time stop at max_holding_period

    Labels: +1 (TP hit), -1 (SL hit), 0 (time stop)
    """

    def __init__(self, sl_multiplier: float = 2.0, tp_multiplier: float = 4.0,
                 max_holding_bars: int = 30):  # 30 H1 bars = ~30 hours
        self.sl_multiplier = sl_multiplier
        self.tp_multiplier = tp_multiplier
        self.max_holding_bars = max_holding_bars

    def label(self, prices: pd.Series, entry_idx: int, atr: float,
              direction: int = 1) -> dict:
        """Label a single trade entry.

        Args:
            prices: Price series (close prices)
            entry_idx: Index of entry bar
            atr: ATR value at entry
            direction: 1 for LONG, -1 for SHORT

        Returns: {label, exit_idx, exit_price, barrier_hit}
        """
        entry_price = prices.iloc[entry_idx]
        upper = entry_price + self.tp_multiplier * atr * direction
        lower = entry_price - self.sl_multiplier * atr * direction

        end_idx = min(entry_idx + self.max_holding_bars, len(prices) - 1)

        for i in range(entry_idx + 1, end_idx + 1):
            price = prices.iloc[i]

            if direction == 1:  # LONG
                if price >= upper:
                    return {"label": 1, "exit_idx": i, "exit_price": float(price), "barrier": "tp"}
                if price <= lower:
                    return {"label": -1, "exit_idx": i, "exit_price": float(price), "barrier": "sl"}
            else:  # SHORT
                if price <= upper:
                    return {"label": 1, "exit_idx": i, "exit_price": float(price), "barrier": "tp"}
                if price >= lower:
                    return {"label": -1, "exit_idx": i, "exit_price": float(price), "barrier": "sl"}

        # Time stop
        exit_price = prices.iloc[end_idx]
        pnl = (exit_price - entry_price) * direction
        label = 1 if pnl > 0 else -1 if pnl < 0 else 0

        return {"label": label, "exit_idx": end_idx,
                "exit_price": float(exit_price), "barrier": "time"}

    def label_series(self, prices: pd.Series, entries: list[int],
                     atrs: list[float], directions: list[int]) -> list[dict]:
        """Label multiple trade entries."""
        return [
            self.label(prices, idx, atr, d)
            for idx, atr, d in zip(entries, atrs, directions, strict=False)
        ]
