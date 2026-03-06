"""Statistical validation: DSR, PBO, Monte Carlo (T080).

Implements Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014),
Probability of Backtest Overfitting via CSCV, and Monte Carlo
permutation testing for drawdown analysis.
"""
from __future__ import annotations

from decimal import Decimal
from itertools import combinations

import numpy as np
import structlog

from src.interfaces.backtest import BacktestResult, ValidationResult

logger = structlog.get_logger(__name__)


class StatisticalValidator:
    """Statistical validation suite for backtest robustness.

    Pass criteria (with 30% haircut applied by default):
    - DSR > 0.95  (deflated Sharpe ratio)
    - PBO < 0.40  (probability of backtest overfitting)
    - MC max DD 95th percentile < 15%
    """

    DEFAULT_DSR_THRESHOLD = Decimal("0.95")
    DEFAULT_PBO_THRESHOLD = Decimal("0.40")
    DEFAULT_MC_DD_THRESHOLD = Decimal("0.15")

    def __init__(
        self,
        dsr_threshold: float = 0.95,
        pbo_threshold: float = 0.40,
        mc_dd_threshold: float = 0.15,
    ) -> None:
        self.dsr_threshold = Decimal(str(dsr_threshold))
        self.pbo_threshold = Decimal(str(pbo_threshold))
        self.mc_dd_threshold = Decimal(str(mc_dd_threshold))

    # ------------------------------------------------------------------
    # Deflated Sharpe Ratio
    # ------------------------------------------------------------------

    def deflated_sharpe_ratio(
        self,
        sharpe: float,
        n_trials: int,
        n_trades: int,
        skew: float,
        kurtosis: float,
    ) -> Decimal:
        """Compute the Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014).

        Adjusts the observed Sharpe ratio for the number of trials
        (strategies tested), non-normality of returns (skew, kurtosis),
        and sample size.

        The DSR is the probability that the observed Sharpe ratio is
        genuinely positive, accounting for multiple testing bias.

        Args:
            sharpe: Observed Sharpe ratio.
            n_trials: Number of strategy variations tested.
            n_trades: Number of trades in the backtest.
            skew: Skewness of trade returns.
            kurtosis: Excess kurtosis of trade returns.

        Returns:
            Deflated Sharpe Ratio as a probability in [0, 1].
        """
        if n_trades <= 1 or n_trials <= 0:
            return Decimal("0")

        # Expected maximum Sharpe under null (Euler-Mascheroni correction)
        euler_mascheroni = 0.5772156649
        expected_max_sharpe = np.sqrt(2 * np.log(n_trials)) - (
            (np.log(np.pi) + euler_mascheroni)
            / (2 * np.sqrt(2 * np.log(n_trials)))
        )

        # Variance of Sharpe ratio estimator (Lo 2002 with skew/kurtosis)
        # Var(SR) = (1 - skew * SR + ((kurtosis - 1) / 4) * SR^2) / (n - 1)
        sr_var = (
            1.0
            - skew * sharpe
            + ((kurtosis - 1) / 4.0) * sharpe ** 2
        ) / (n_trades - 1)

        sr_std = np.sqrt(max(sr_var, 1e-10))

        # DSR = Phi((SR - E[max SR]) / std(SR))
        z_score = (sharpe - expected_max_sharpe) / sr_std

        # Use standard normal CDF (Phi)
        from scipy.stats import norm  # type: ignore[import-untyped]
        dsr_value = float(norm.cdf(z_score))

        logger.info(
            "dsr_calculated",
            observed_sharpe=round(sharpe, 4),
            expected_max_sharpe=round(expected_max_sharpe, 4),
            sr_std=round(sr_std, 4),
            dsr=round(dsr_value, 4),
            n_trials=n_trials,
            n_trades=n_trades,
        )

        return Decimal(str(round(dsr_value, 6)))

    # ------------------------------------------------------------------
    # Probability of Backtest Overfitting (CSCV)
    # ------------------------------------------------------------------

    def probability_backtest_overfitting(
        self,
        results: list[list[float]],
        n_subsets: int = 16,
    ) -> Decimal:
        """Compute PBO using Combinatorially Symmetric Cross-Validation.

        Splits trade return series into n_subsets, evaluates Sharpe ratio
        on all combinations of in-sample/out-of-sample splits, and
        calculates the fraction where the best IS strategy underperforms
        OOS.

        Args:
            results: List of return series (one per strategy variant).
                     Each inner list contains per-trade returns.
            n_subsets: Number of subsets to split data into (default 16).
                       Must be even.

        Returns:
            PBO as a probability in [0, 1]. Lower is better.
        """
        if not results or len(results) < 2:
            return Decimal("1")  # Cannot validate, assume overfitted

        # Use the longest return series for splitting
        n_strategies = len(results)

        # Pad all series to the same length
        max_len = max(len(r) for r in results)
        if max_len < n_subsets:
            logger.warning(
                "pbo_insufficient_data",
                max_len=max_len,
                n_subsets=n_subsets,
            )
            return Decimal("1")

        # Build a matrix: rows = observations, cols = strategies
        matrix = np.zeros((max_len, n_strategies))
        for col, series in enumerate(results):
            np.array(series + [0.0] * (max_len - len(series)))
            matrix[:col + 1] = 0  # Reset to avoid confusion
            matrix[:len(series), col] = np.array(series)

        # Split observations into n_subsets blocks
        block_size = max_len // n_subsets
        if block_size == 0:
            return Decimal("1")

        blocks = []
        for i in range(n_subsets):
            start_idx = i * block_size
            end_idx = start_idx + block_size
            blocks.append(matrix[start_idx:end_idx, :])

        # Generate all combinations: choose n_subsets/2 blocks for IS
        half = n_subsets // 2
        all_indices = list(range(n_subsets))
        combos = list(combinations(all_indices, half))

        # Limit combinations to avoid combinatorial explosion
        max_combos = 1000
        if len(combos) > max_combos:
            rng = np.random.default_rng(42)
            combo_indices = rng.choice(len(combos), size=max_combos, replace=False)
            combos = [combos[i] for i in combo_indices]

        overfit_count = 0

        for is_indices in combos:
            oos_indices = tuple(i for i in all_indices if i not in is_indices)

            # Compute IS Sharpe per strategy
            is_data = np.vstack([blocks[i] for i in is_indices])
            oos_data = np.vstack([blocks[i] for i in oos_indices])

            is_sharpes = np.zeros(n_strategies)
            oos_sharpes = np.zeros(n_strategies)

            for s in range(n_strategies):
                is_returns = is_data[:, s]
                oos_returns = oos_data[:, s]

                is_std = np.std(is_returns, ddof=1) if len(is_returns) > 1 else 1.0
                oos_std = np.std(oos_returns, ddof=1) if len(oos_returns) > 1 else 1.0

                is_sharpes[s] = (np.mean(is_returns) / is_std) if is_std > 0 else 0.0
                oos_sharpes[s] = (np.mean(oos_returns) / oos_std) if oos_std > 0 else 0.0

            # Best IS strategy
            best_is_strategy = int(np.argmax(is_sharpes))

            # Rank of the best-IS strategy in OOS
            oos_rank = int(np.sum(oos_sharpes >= oos_sharpes[best_is_strategy]))

            # Overfit if best IS strategy is in the bottom half OOS
            if oos_rank > n_strategies // 2:
                overfit_count += 1

        pbo = overfit_count / len(combos) if combos else 1.0

        logger.info(
            "pbo_calculated",
            pbo=round(pbo, 4),
            n_combos=len(combos),
            overfit_count=overfit_count,
            n_strategies=n_strategies,
        )

        return Decimal(str(round(pbo, 6)))

    # ------------------------------------------------------------------
    # Monte Carlo Permutation
    # ------------------------------------------------------------------

    def monte_carlo_permutation(
        self,
        trades: list[dict],
        n_permutations: int = 10000,
    ) -> Decimal:
        """Monte Carlo permutation test for maximum drawdown.

        Shuffles the trade sequence n_permutations times and recalculates
        maximum drawdown for each permutation. Returns the 95th percentile
        of the max drawdown distribution.

        This tests whether the observed drawdown is consistent with
        random ordering, helping detect path-dependent overfitting.

        Args:
            trades: List of trade dicts with 'pnl_pips' key.
            n_permutations: Number of random permutations (default 10000).

        Returns:
            95th percentile of max drawdown distribution (as positive fraction).
        """
        if not trades:
            return Decimal("0")

        pnls = np.array([float(t["pnl_pips"]) for t in trades])
        total_pnl = np.sum(np.abs(pnls))

        if total_pnl == 0:
            return Decimal("0")

        rng = np.random.default_rng(42)
        max_drawdowns = np.zeros(n_permutations)

        for perm in range(n_permutations):
            shuffled = rng.permutation(pnls)
            cumulative = np.cumsum(shuffled)
            peak = np.maximum.accumulate(cumulative)
            drawdown = cumulative - peak
            max_drawdowns[perm] = abs(float(np.min(drawdown)))

        # Normalize to fraction of total absolute PnL for percentage
        # Use the starting equity concept: DD as fraction of peak
        max_drawdowns_pct = max_drawdowns / total_pnl if total_pnl > 0 else max_drawdowns

        percentile_95 = float(np.percentile(max_drawdowns_pct, 95))

        logger.info(
            "mc_permutation_complete",
            n_permutations=n_permutations,
            median_max_dd=round(float(np.median(max_drawdowns_pct)), 4),
            p95_max_dd=round(percentile_95, 4),
            n_trades=len(trades),
        )

        return Decimal(str(round(percentile_95, 6)))

    # ------------------------------------------------------------------
    # Unified validation
    # ------------------------------------------------------------------

    def validate(
        self,
        backtest_result: BacktestResult,
        haircut: float = 0.30,
        n_trials: int = 1,
    ) -> ValidationResult:
        """Run all 3 statistical tests with haircut applied.

        Applies a 30% haircut to the Sharpe ratio before DSR evaluation,
        simulating a conservative view of expected live performance.

        Args:
            backtest_result: The backtest result to validate.
            haircut: Fraction to reduce Sharpe by (default 0.30 = 30%).
            n_trials: Number of strategy variants tested for DSR.

        Returns:
            ValidationResult with pass/fail for each test.
        """
        logger.info(
            "validation_start",
            strategy_id=backtest_result.strategy_id,
            haircut=haircut,
        )

        # Apply haircut to Sharpe
        raw_sharpe = float(backtest_result.sharpe_ratio)
        haircutted_sharpe = raw_sharpe * (1.0 - haircut)

        # Compute trade return statistics
        trades = backtest_result.trades
        if trades:
            pnls = np.array([float(t.get("pnl_pips", t.get("pnl", 0))) for t in trades])
            skew = float(np.mean(((pnls - np.mean(pnls)) / (np.std(pnls, ddof=1) + 1e-10)) ** 3)) if len(pnls) > 2 else 0.0
            excess_kurtosis = float(np.mean(((pnls - np.mean(pnls)) / (np.std(pnls, ddof=1) + 1e-10)) ** 4)) - 3.0 if len(pnls) > 3 else 0.0
        else:
            pnls = np.array([])
            skew = 0.0
            excess_kurtosis = 0.0

        # 1. Deflated Sharpe Ratio
        dsr = self.deflated_sharpe_ratio(
            sharpe=haircutted_sharpe,
            n_trials=max(n_trials, 1),
            n_trades=backtest_result.num_trades,
            skew=skew,
            kurtosis=excess_kurtosis,
        )
        dsr_pass = dsr > self.dsr_threshold

        # 2. Probability of Backtest Overfitting
        # For single-strategy validation, use the trade PnL series
        if trades:
            trade_returns = [float(t.get("pnl_pips", t.get("pnl", 0))) for t in trades]
            # Create synthetic "alternative" strategies by shifting returns
            alt_strategies = [trade_returns]
            for shift in range(1, min(5, len(trade_returns))):
                alt_strategies.append(trade_returns[shift:] + trade_returns[:shift])
            pbo = self.probability_backtest_overfitting(alt_strategies)
        else:
            pbo = Decimal("1")
        pbo_pass = pbo < self.pbo_threshold

        # 3. Monte Carlo Permutation
        mc_max_dd_95 = self.monte_carlo_permutation(trades)
        mc_pass = mc_max_dd_95 < self.mc_dd_threshold

        overall = dsr_pass and pbo_pass and mc_pass

        result = ValidationResult(
            dsr=dsr,
            dsr_pass=dsr_pass,
            pbo=pbo,
            pbo_pass=pbo_pass,
            mc_max_dd_95=mc_max_dd_95,
            mc_pass=mc_pass,
            overall_pass=overall,
        )

        logger.info(
            "validation_complete",
            strategy_id=backtest_result.strategy_id,
            dsr=str(dsr),
            dsr_pass=dsr_pass,
            pbo=str(pbo),
            pbo_pass=pbo_pass,
            mc_max_dd_95=str(mc_max_dd_95),
            mc_pass=mc_pass,
            overall_pass=overall,
        )

        return result
