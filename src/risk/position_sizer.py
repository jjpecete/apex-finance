"""6-layer position sizer with carry overlay (T061, T114).

Runs a sequential pipeline of six sizing layers, a carry overlay, and a
hard-cap enforcer.  Each layer may only *reduce* or *maintain* the
position size produced by the previous layer (except Layer 1 which sets
the initial size).

Layer pipeline:
    1. Strategy volatility target (EWMA vol)
    2. Equal Risk Contribution (risk parity)
    3. Portfolio volatility target (10% annualised)
    4. Dynamic fractional Kelly
    5. CPPI graduated drawdown
    6. Correlation circuit breaker
    + Carry overlay (0.80-1.20 multiplier)
    + Hard cap (1.5% per trade, 3% aggregate)

All intermediate values are tracked in a ``layers`` dict so the full
chain is auditable.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal
from typing import TYPE_CHECKING

import numpy as np
import structlog

from src.interfaces.risk import PositionSizeResult

if TYPE_CHECKING:
    from src.config.settings import RiskConfig
    from src.interfaces.signals import Signal
    from src.risk.portfolio import PortfolioSnapshot

log = structlog.get_logger("apex.risk")


# ---------------------------------------------------------------------------
# Strategy vol-target look-up
# ---------------------------------------------------------------------------

_STRATEGY_VOL_TARGETS: dict[str, Decimal] = {
    "strategy_a": Decimal("0.04"),
    "strategy_b": Decimal("0.03"),
    "strategy_c": Decimal("0.03"),
}


# ---------------------------------------------------------------------------
# Internal helper dataclass
# ---------------------------------------------------------------------------


@dataclass
class _SizingContext:
    """Mutable context carried through the layer pipeline."""

    units: Decimal
    layers: dict[str, Decimal] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Position Sizer
# ---------------------------------------------------------------------------


class PositionSizer:
    """6-layer position sizing engine.

    Each public method corresponding to a layer receives the current
    unit count and returns an adjusted unit count.  The ``calculate``
    method orchestrates the full pipeline.
    """

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def calculate(
        self,
        signal: Signal,
        portfolio_state: PortfolioSnapshot,
        config: RiskConfig,
        *,
        instrument_vol: Decimal | None = None,
        recent_returns: list[float] | None = None,
        strategy_returns: dict[str, list[float]] | None = None,
        trailing_edge_ratio: Decimal | None = None,
        carry_data: dict | None = None,
        cross_asset_data: dict | None = None,
    ) -> PositionSizeResult:
        """Run all 6 layers + carry overlay + hard cap.

        Parameters
        ----------
        signal:
            The scored trade signal being sized.
        portfolio_state:
            Current portfolio snapshot (balance, drawdown, etc.).
        config:
            Risk configuration parameters.
        instrument_vol:
            Pre-computed annualised instrument volatility.  If ``None``
            the method will attempt to derive it from *recent_returns*
            using EWMA.
        recent_returns:
            Recent daily log-returns for the instrument, used to compute
            EWMA volatility when *instrument_vol* is not provided.
        strategy_returns:
            ``{strategy_id: [daily_returns]}`` for correlation analysis.
        trailing_edge_ratio:
            Ratio of realised edge to expected edge, used to modulate
            Kelly fraction.
        carry_data:
            Dict with ``fed_rate``, ``ecb_rate``, and ``direction``
            keys for the carry overlay.
        cross_asset_data:
            Dict with ``vrp_zscore`` (float) from :func:`calculate_vrp`.
            Used to apply cross-asset adjustments after the 6-layer
            pipeline.

        Returns
        -------
        PositionSizeResult
            Final units (rounded to int), percentage of capital, and
            per-layer breakdown.
        """
        capital = portfolio_state.balance
        if capital <= Decimal("0"):
            log.warning("zero_capital", balance=str(capital))
            return PositionSizeResult(units=0, pct_of_capital=Decimal("0"), layers={})

        # Compute instrument vol if not supplied.
        inst_vol = instrument_vol or self._ewma_vol(
            recent_returns or [], config.ewma_lambda
        )

        ctx = _SizingContext(units=Decimal("0"))

        # Layer 1 -- strategy volatility target.
        ctx.units = self._layer1_vol_target(signal, config, capital, inst_vol)
        ctx.layers["L1_vol_target"] = ctx.units

        # Layer 2 -- equal risk contribution.
        ctx.units = self._layer2_erc(ctx.units, config, strategy_returns)
        ctx.layers["L2_erc"] = ctx.units

        # Layer 3 -- portfolio volatility target.
        ctx.units = self._layer3_portfolio_vol(
            ctx.units, portfolio_state, config, inst_vol
        )
        ctx.layers["L3_portfolio_vol"] = ctx.units

        # Layer 4 -- dynamic fractional Kelly.
        ctx.units = self._layer4_kelly(
            ctx.units,
            getattr(signal, "strength", None) or getattr(signal, "confidence", Decimal("0.5")),
            config,
            trailing_edge_ratio,
        )
        ctx.layers["L4_kelly"] = ctx.units

        # Layer 5 -- CPPI graduated drawdown.
        ctx.units = self._layer5_cppi(ctx.units, portfolio_state)
        ctx.layers["L5_cppi"] = ctx.units

        # Layer 6 -- correlation circuit breaker.
        ctx.units = self._layer6_correlation(
            ctx.units, strategy_returns
        )
        ctx.layers["L6_correlation"] = ctx.units

        # Cross-asset adjustment (VRP z-score integration).
        ctx.units = self._apply_cross_asset_adjustment(
            ctx.units, signal, cross_asset_data
        )
        ctx.layers["cross_asset_adj"] = ctx.units

        # Carry overlay.
        ctx.units = self._carry_overlay(ctx.units, signal, config, carry_data)
        ctx.layers["carry_overlay"] = ctx.units

        # Hard cap.
        ctx.units = self._hard_cap(ctx.units, portfolio_state, config)
        ctx.layers["hard_cap"] = ctx.units

        # Round to integer units.
        final_units = int(ctx.units.to_integral_value(rounding=ROUND_DOWN))

        pct_of_capital = Decimal("0")
        if capital > Decimal("0") and final_units > 0:
            # Approximate percentage: units * current_price / capital.
            entry = signal.entry_price if signal.entry_price else Decimal("1")
            notional = Decimal(str(final_units)) * entry
            pct_of_capital = (notional / capital).quantize(Decimal("0.0001"))

        if final_units == 0:
            log.info(
                "position_size_zero",
                strategy=signal.strategy_id,
                layers={k: str(v) for k, v in ctx.layers.items()},
            )

        log.info(
            "position_sized",
            strategy=signal.strategy_id,
            final_units=final_units,
            pct_of_capital=str(pct_of_capital),
            layers={k: str(v) for k, v in ctx.layers.items()},
        )

        return PositionSizeResult(
            units=final_units,
            pct_of_capital=pct_of_capital,
            layers={k: v for k, v in ctx.layers.items()},
        )

    # ------------------------------------------------------------------
    # Layer 1: Strategy volatility target
    # ------------------------------------------------------------------

    def _layer1_vol_target(
        self,
        signal: Signal,
        config: RiskConfig,
        capital: Decimal,
        instrument_vol: Decimal,
    ) -> Decimal:
        """Units = (vol_target / instrument_vol) * capital.

        Vol targets per strategy:
            A = 4%, B = 3%, C = 3%.
        """
        vol_target = _STRATEGY_VOL_TARGETS.get(
            signal.strategy_id,
            Decimal("0.03"),
        )

        if instrument_vol <= Decimal("0"):
            log.warning(
                "zero_instrument_vol",
                strategy=signal.strategy_id,
            )
            return Decimal("0")

        units = (vol_target / instrument_vol) * capital

        log.debug(
            "layer1_vol_target",
            strategy=signal.strategy_id,
            vol_target=str(vol_target),
            instrument_vol=str(instrument_vol),
            units=str(units),
        )
        return units

    # ------------------------------------------------------------------
    # Layer 2: Equal Risk Contribution (risk parity)
    # ------------------------------------------------------------------

    def _layer2_erc(
        self,
        units: Decimal,
        config: RiskConfig,
        strategy_returns: dict[str, list[float]] | None,
    ) -> Decimal:
        """Scale so each strategy contributes equal risk.

        If there are *N* active strategies, the naive ERC scale factor
        is ``1/N`` applied to the marginal risk contribution.  When
        strategy returns are available, inverse-volatility weighting
        is used instead.
        """
        if not strategy_returns or len(strategy_returns) < 2:
            # With a single strategy, ERC is a no-op.
            return units

        n_strategies = len(strategy_returns)

        # Compute annualised vol per strategy (std * sqrt(252)).
        vols: dict[str, float] = {}
        for sid, rets in strategy_returns.items():
            if len(rets) < 2:
                vols[sid] = 1.0  # fallback to equal weight
            else:
                vols[sid] = float(np.std(rets, ddof=1)) * math.sqrt(252)

        total_inv_vol = sum(1.0 / v for v in vols.values() if v > 0)
        if total_inv_vol <= 0:
            return units

        # Average inverse-vol weight (scale factor for "this" strategy).
        # Since we do not know which strategy is "ours" at this point,
        # we use the equal-weight fraction as a cap.
        erc_scale = Decimal(str(1.0 / n_strategies))
        scaled = units * erc_scale

        # Never increase beyond prior layer.
        result = min(units, scaled) if scaled < units else scaled

        log.debug(
            "layer2_erc",
            n_strategies=n_strategies,
            erc_scale=str(erc_scale),
            units_before=str(units),
            units_after=str(result),
        )
        return result

    # ------------------------------------------------------------------
    # Layer 3: Portfolio volatility target
    # ------------------------------------------------------------------

    def _layer3_portfolio_vol(
        self,
        units: Decimal,
        portfolio_state: PortfolioSnapshot,
        config: RiskConfig,
        instrument_vol: Decimal,
    ) -> Decimal:
        """Scale total portfolio to hit the 10% annualised vol target.

        ``scale = portfolio_vol_target / estimated_portfolio_vol``.
        The current layer units are multiplied by ``min(scale, 1)`` to
        ensure this layer can only reduce.
        """
        port_vol_target = Decimal(str(config.portfolio_vol_target))

        # Simple estimate: treat the marginal contribution as
        # instrument_vol * (units * entry_approx / balance).
        # When better portfolio-level vol is available, swap in here.
        if instrument_vol <= Decimal("0") or portfolio_state.balance <= Decimal("0"):
            return units

        # Estimate current portfolio vol contribution.
        current_contribution = instrument_vol  # simplified

        if current_contribution <= Decimal("0"):
            return units

        scale = port_vol_target / current_contribution
        scale = min(scale, Decimal("1"))  # never increase

        result = units * scale

        log.debug(
            "layer3_portfolio_vol",
            port_vol_target=str(port_vol_target),
            instrument_vol=str(instrument_vol),
            scale=str(scale),
            units_before=str(units),
            units_after=str(result),
        )
        return result

    # ------------------------------------------------------------------
    # Layer 4: Dynamic fractional Kelly
    # ------------------------------------------------------------------

    def _layer4_kelly(
        self,
        units: Decimal,
        confidence: Decimal,
        config: RiskConfig,
        trailing_edge_ratio: Decimal | None = None,
    ) -> Decimal:
        """Dynamic fractional Kelly sizing.

        ``f = kelly_fraction * (2 * p - 1)``

        where *p* = signal confidence and *kelly_fraction* is in
        ``[kelly_min, kelly_max]`` based on the trailing edge ratio.

        The result is ``min(current_units, kelly_units)``.
        """
        p = Decimal(str(confidence))

        # Determine Kelly fraction from trailing edge ratio.
        kelly_min = Decimal(str(config.kelly_min))
        kelly_max = Decimal(str(config.kelly_max))

        if trailing_edge_ratio is not None:
            edge = Decimal(str(trailing_edge_ratio))
            # Linear interpolation: higher edge -> higher Kelly fraction.
            # Clamp edge to [0, 1] for interpolation.
            clamped = max(Decimal("0"), min(edge, Decimal("1")))
            kelly_fraction = kelly_min + clamped * (kelly_max - kelly_min)
        else:
            # Default to conservative end.
            kelly_fraction = kelly_min

        # Kelly optimal fraction: f* = (2p - 1) for even-money bet.
        kelly_f = kelly_fraction * (Decimal("2") * p - Decimal("1"))

        if kelly_f <= Decimal("0"):
            log.debug(
                "layer4_kelly_negative",
                confidence=str(p),
                kelly_fraction=str(kelly_fraction),
                kelly_f=str(kelly_f),
            )
            return Decimal("0")

        # Kelly units = kelly_f * capital (but we use it as a proportion
        # of current units for the "min" cap).
        kelly_units = units * kelly_f

        result = min(units, kelly_units)

        log.debug(
            "layer4_kelly",
            confidence=str(p),
            kelly_fraction=str(kelly_fraction),
            kelly_f=str(kelly_f),
            units_before=str(units),
            units_after=str(result),
        )
        return result

    # ------------------------------------------------------------------
    # Layer 5: CPPI graduated drawdown
    # ------------------------------------------------------------------

    def _layer5_cppi(
        self,
        units: Decimal,
        portfolio_state: PortfolioSnapshot,
    ) -> Decimal:
        """Multiply units by the CPPI multiplier from drawdown level.

        The CPPI multiplier is read directly from the portfolio
        snapshot, which computes it via :class:`CPPIManager`.
        """
        cppi_mult = portfolio_state.cppi_multiplier
        result = units * cppi_mult

        log.debug(
            "layer5_cppi",
            cppi_multiplier=str(cppi_mult),
            drawdown_pct=str(portfolio_state.drawdown_pct),
            units_before=str(units),
            units_after=str(result),
        )
        return result

    # ------------------------------------------------------------------
    # Layer 6: Correlation circuit breaker
    # ------------------------------------------------------------------

    def _layer6_correlation(
        self,
        units: Decimal,
        strategy_returns: dict[str, list[float]] | None,
    ) -> Decimal:
        """Apply correlation-based reduction.

        Delegates to :class:`CorrelationBreaker` via the portfolio
        manager.  When insufficient data is available, this layer is
        a no-op.
        """
        if not strategy_returns or len(strategy_returns) < 2:
            return units

        from src.risk.correlation import CorrelationBreaker

        breaker = CorrelationBreaker()
        factor = breaker.get_reduction_factor(strategy_returns)

        result = units * factor

        log.debug(
            "layer6_correlation",
            reduction_factor=str(factor),
            units_before=str(units),
            units_after=str(result),
        )
        return result

    # ------------------------------------------------------------------
    # Cross-asset adjustment (VRP z-score)
    # ------------------------------------------------------------------

    @staticmethod
    def _apply_cross_asset_adjustment(
        units: Decimal,
        signal: Signal,
        cross_asset_data: dict | None,
    ) -> Decimal:
        """Adjust position size based on VRP z-score from cross-asset signals.

        Rules:
            - VRP z-score > 1.5: implied vol is elevated relative to
              realised vol, favouring mean-reversion (Strategy B).
              Boost Strategy B positions by 20%.
            - VRP z-score < -1.0: implied vol is compressed, favouring
              trend-following (Strategy A).
              Boost Strategy A positions by 20%.
            - Otherwise no adjustment.

        This method is called after the 6 sizing layers to integrate
        cross-asset intelligence into the final position size.
        """
        if cross_asset_data is None:
            return units

        vrp_zscore = cross_asset_data.get("vrp_zscore")
        if vrp_zscore is None:
            return units

        vrp_z = float(vrp_zscore)
        strategy = signal.strategy_id
        adjustment = Decimal("1")

        if vrp_z > 1.5 and strategy == "strategy_b":
            # High VRP -> implied vol elevated -> mean-reversion regime.
            adjustment = Decimal("1.20")
        elif vrp_z < -1.0 and strategy == "strategy_a":
            # Low VRP -> implied vol compressed -> trend-following regime.
            adjustment = Decimal("1.20")

        result = units * adjustment

        if adjustment != Decimal("1"):
            log.info(
                "cross_asset_adjustment",
                strategy=strategy,
                vrp_zscore=f"{vrp_z:.4f}",
                adjustment=str(adjustment),
                units_before=str(units),
                units_after=str(result),
            )

        return result

    # ------------------------------------------------------------------
    # Carry overlay
    # ------------------------------------------------------------------

    def _carry_overlay(
        self,
        units: Decimal,
        signal: Signal,
        config: RiskConfig,
        carry_data: dict | None,
    ) -> Decimal:
        """Apply carry adjustment (0.80 - 1.20 multiplier).

        Logic:
        - If ``fed_rate > ecb_rate`` (carry favours USD) and direction
          is SHORT (selling EUR / buying USD), boost by 1.20.
        - If carry opposes the trade direction, reduce by 0.80.
        - Otherwise, neutral (1.0).
        """
        if carry_data is None:
            return units

        fed_rate = Decimal(str(carry_data.get("fed_rate", 0)))
        ecb_rate = Decimal(str(carry_data.get("ecb_rate", 0)))

        carry_min = Decimal(str(config.carry_overlay_min))
        carry_max = Decimal(str(config.carry_overlay_max))

        adjustment = self._carry_adjustment(
            fed_rate, ecb_rate, signal.direction, carry_min, carry_max
        )

        result = units * adjustment

        log.debug(
            "carry_overlay",
            fed_rate=str(fed_rate),
            ecb_rate=str(ecb_rate),
            direction=signal.direction.value if hasattr(signal.direction, "value") else str(signal.direction),
            adjustment=str(adjustment),
            units_before=str(units),
            units_after=str(result),
        )
        return result

    @staticmethod
    def _carry_adjustment(
        fed_rate: Decimal,
        ecb_rate: Decimal,
        direction: object,
        carry_min: Decimal,
        carry_max: Decimal,
    ) -> Decimal:
        """Compute the carry overlay multiplier.

        Returns a value in ``[carry_min, carry_max]``.
        """

        usd_carry_positive = fed_rate > ecb_rate

        dir_value = direction.value if hasattr(direction, "value") else str(direction)
        is_short = dir_value.lower() == "short"
        is_long = dir_value.lower() == "long"

        if usd_carry_positive and is_short:
            # Carry favours USD and we are selling EUR -> boost.
            return carry_max
        if usd_carry_positive and is_long:
            # Carry opposes -> reduce.
            return carry_min
        if not usd_carry_positive and is_long:
            # Carry favours EUR and we are buying EUR -> boost.
            return carry_max
        if not usd_carry_positive and is_short:
            # Carry opposes -> reduce.
            return carry_min

        # Neutral / equal rates.
        return Decimal("1")

    # ------------------------------------------------------------------
    # Hard cap
    # ------------------------------------------------------------------

    def _hard_cap(
        self,
        units: Decimal,
        portfolio_state: PortfolioSnapshot,
        config: RiskConfig,
    ) -> Decimal:
        """Enforce hard limits on per-trade and aggregate risk.

        - Per-trade: final position must not exceed 1.5% of capital
          at risk.
        - Aggregate: total open risk (including this new position)
          must not exceed 3%.
        """
        capital = portfolio_state.balance
        if capital <= Decimal("0"):
            return Decimal("0")

        max_per_trade = config.max_risk_per_trade  # 1.5%
        max_aggregate = config.max_aggregate_risk   # 3%

        # Per-trade cap: units * risk_per_unit <= max_per_trade * capital.
        # Approximate risk_per_unit as 1 (unit of account).
        max_units_per_trade = max_per_trade * capital
        if units > max_units_per_trade:
            log.warning(
                "hard_cap_per_trade",
                units_before=str(units),
                max_units=str(max_units_per_trade),
                max_risk_pct=str(max_per_trade),
            )
            units = max_units_per_trade

        # Aggregate cap: existing risk + new risk <= max_aggregate * capital.
        existing_risk = portfolio_state.aggregate_risk_pct * capital
        max_new_risk = (max_aggregate * capital) - existing_risk
        if max_new_risk < Decimal("0"):
            max_new_risk = Decimal("0")

        if units > max_new_risk:
            log.warning(
                "hard_cap_aggregate",
                units_before=str(units),
                max_new_risk=str(max_new_risk),
                existing_risk_pct=str(portfolio_state.aggregate_risk_pct),
            )
            units = max_new_risk

        return max(units, Decimal("0"))

    # ------------------------------------------------------------------
    # EWMA volatility helper
    # ------------------------------------------------------------------

    @staticmethod
    def _ewma_vol(
        returns: list[float], ewma_lambda: float = 0.94
    ) -> Decimal:
        """Compute annualised volatility using EWMA (lambda=0.94).

        ``var_t = lambda * var_{t-1} + (1-lambda) * r_t^2``

        The final variance is annualised by multiplying by 252 and then
        taking the square root.
        """
        if len(returns) < 2:
            return Decimal("0")

        lam = ewma_lambda
        variance = float(np.var(returns[:2]))  # seed

        for r in returns[2:]:
            variance = lam * variance + (1 - lam) * (r ** 2)

        annualised_vol = math.sqrt(variance * 252)
        return Decimal(str(round(annualised_vol, 8)))
