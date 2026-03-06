"""CPPI graduated drawdown control (T062).

Implements Constant Proportion Portfolio Insurance with graduated
drawdown levels.  As the portfolio draws down through predefined
thresholds, trading capacity is progressively reduced until a full
halt is triggered.

Levels (default):
    0-3%    -> multiplier 1.00  (full capacity)
    3-5%    -> multiplier 0.75
    5-10%   -> multiplier 0.50
    10-15%  -> multiplier 0.25
    >= 15%  -> multiplier 0.00  (trading halted)
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from src.config.settings import RiskConfig

log = structlog.get_logger("apex.risk")


class CPPIManager:
    """Constant Proportion Portfolio Insurance with graduated levels.

    Each level maps a drawdown threshold to a position-size multiplier.
    The multiplier is applied to the position size computed by upstream
    layers.  When drawdown reaches the halt level the multiplier drops
    to zero, effectively stopping all new trades.
    """

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    def __init__(self, config: RiskConfig) -> None:
        self.levels: list[tuple[Decimal, Decimal]] = [
            (Decimal(str(config.cppi_level_1_dd)), Decimal(str(config.cppi_level_1_mult))),
            (Decimal(str(config.cppi_level_2_dd)), Decimal(str(config.cppi_level_2_mult))),
            (Decimal(str(config.cppi_level_3_dd)), Decimal(str(config.cppi_level_3_mult))),
            (Decimal(str(config.cppi_halt_dd)), Decimal("0")),
        ]
        # Keep track of the last multiplier so we can emit change events.
        self._previous_multiplier: Decimal = Decimal("1")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_multiplier(self, current_drawdown_pct: Decimal) -> Decimal:
        """Return the CPPI multiplier for *current_drawdown_pct*.

        The drawdown percentage should be expressed as a positive
        fraction (e.g. ``Decimal("0.04")`` for a 4% drawdown).

        Graduated mapping (using defaults):
            [0, 0.03)   -> 1.00
            [0.03, 0.05) -> 0.75
            [0.05, 0.10) -> 0.50
            [0.10, 0.15) -> 0.25
            >= 0.15      -> 0.00
        """
        dd = Decimal(str(current_drawdown_pct))
        multiplier = Decimal("1")

        for threshold, mult in self.levels:
            if dd >= threshold:
                multiplier = mult
            else:
                break

        # Emit a log event when the multiplier changes from its previous
        # value, so that drawdown escalation is clearly visible in logs.
        if multiplier != self._previous_multiplier:
            log.warning(
                "cppi_multiplier_changed",
                previous=str(self._previous_multiplier),
                current=str(multiplier),
                drawdown_pct=str(dd),
            )
            self._previous_multiplier = multiplier

        return multiplier

    def get_floor(self, peak_equity: Decimal) -> Decimal:
        """Compute the CPPI floor value.

        The floor is the equity level at which the halt threshold is
        breached.  ``floor = peak_equity * (1 - halt_dd)``.
        """
        halt_dd = self.levels[-1][0]
        return Decimal(str(peak_equity)) * (Decimal("1") - halt_dd)

    def get_cushion(self, current_equity: Decimal, floor: Decimal) -> Decimal:
        """Return the distance between current equity and the floor.

        A positive cushion means room to trade; zero or negative means
        the halt threshold has been reached.
        """
        return max(Decimal(str(current_equity)) - Decimal(str(floor)), Decimal("0"))

    def should_halt(self, current_drawdown_pct: Decimal) -> bool:
        """Return ``True`` when drawdown has reached the halt level."""
        halt_dd = self.levels[-1][0]
        halted = Decimal(str(current_drawdown_pct)) >= halt_dd

        if halted:
            log.warning(
                "cppi_trading_halted",
                drawdown_pct=str(current_drawdown_pct),
                halt_threshold=str(halt_dd),
            )

        return halted
