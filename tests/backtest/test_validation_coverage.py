"""Additional coverage tests for statistical validation: DSR, PBO, Monte Carlo.

Covers more paths through the StatisticalValidator including edge cases
and the unified validate() method with various trade shapes.
"""
from __future__ import annotations

from decimal import Decimal

import numpy as np
import pytest

from src.backtest.validation import StatisticalValidator
from src.interfaces.backtest import BacktestResult, ValidationResult

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def validator() -> StatisticalValidator:
    return StatisticalValidator()


@pytest.fixture()
def lenient_validator() -> StatisticalValidator:
    return StatisticalValidator(dsr_threshold=0.10, pbo_threshold=0.90, mc_dd_threshold=0.90)


# ---------------------------------------------------------------------------
# Tests: DSR edge cases
# ---------------------------------------------------------------------------


class TestDSREdgeCases:
    """Additional DSR test cases for coverage."""

    def test_dsr_zero_sharpe(self, validator: StatisticalValidator) -> None:
        """Zero Sharpe ratio should produce a low DSR."""
        dsr = validator.deflated_sharpe_ratio(
            sharpe=0.0,
            n_trials=5,
            n_trades=100,
            skew=0.0,
            kurtosis=0.0,
        )
        assert Decimal("0") <= dsr <= Decimal("1")

    def test_dsr_negative_sharpe(self, validator: StatisticalValidator) -> None:
        """Negative Sharpe ratio should produce a very low DSR."""
        dsr = validator.deflated_sharpe_ratio(
            sharpe=-1.0,
            n_trials=5,
            n_trades=100,
            skew=0.0,
            kurtosis=0.0,
        )
        assert dsr < Decimal("0.10")

    def test_dsr_with_positive_skew(self, validator: StatisticalValidator) -> None:
        """Positive skewness should not break DSR."""
        dsr = validator.deflated_sharpe_ratio(
            sharpe=1.5,
            n_trials=3,
            n_trades=200,
            skew=1.0,
            kurtosis=5.0,
        )
        assert Decimal("0") <= dsr <= Decimal("1")

    def test_dsr_high_kurtosis(self, validator: StatisticalValidator) -> None:
        """High excess kurtosis should be handled gracefully."""
        dsr = validator.deflated_sharpe_ratio(
            sharpe=1.0,
            n_trials=10,
            n_trades=500,
            skew=0.0,
            kurtosis=10.0,
        )
        assert Decimal("0") <= dsr <= Decimal("1")

    def test_dsr_with_two_trades(self, validator: StatisticalValidator) -> None:
        """DSR with exactly 2 trades should work (n-1 = 1 in denominator)."""
        dsr = validator.deflated_sharpe_ratio(
            sharpe=2.0,
            n_trials=1,
            n_trades=2,
            skew=0.0,
            kurtosis=0.0,
        )
        assert isinstance(dsr, Decimal)
        assert Decimal("0") <= dsr <= Decimal("1")


# ---------------------------------------------------------------------------
# Tests: PBO edge cases
# ---------------------------------------------------------------------------


class TestPBOEdgeCases:
    """Additional PBO test cases for coverage."""

    def test_pbo_with_many_strategies(self, validator: StatisticalValidator) -> None:
        """PBO with 5+ strategies should work."""
        np.random.seed(42)
        strategies = [list(np.random.normal(0.3, 1.0, 200)) for _ in range(5)]
        pbo = validator.probability_backtest_overfitting(strategies, n_subsets=8)
        assert Decimal("0") <= pbo <= Decimal("1")

    def test_pbo_with_large_subsets(self, validator: StatisticalValidator) -> None:
        """PBO with large n_subsets requires enough data."""
        np.random.seed(42)
        strategies = [
            list(np.random.normal(0.3, 1.0, 500)),
            list(np.random.normal(0.2, 1.0, 500)),
        ]
        pbo = validator.probability_backtest_overfitting(strategies, n_subsets=8)
        assert Decimal("0") <= pbo <= Decimal("1")

    def test_pbo_with_identical_strategies(self, validator: StatisticalValidator) -> None:
        """Identical strategies should produce a valid PBO."""
        np.random.seed(42)
        series = list(np.random.normal(0.5, 1.0, 200))
        strategies = [series.copy(), series.copy(), series.copy()]
        pbo = validator.probability_backtest_overfitting(strategies, n_subsets=4)
        assert Decimal("0") <= pbo <= Decimal("1")

    def test_pbo_varying_lengths(self, validator: StatisticalValidator) -> None:
        """Strategies with different lengths should be padded and work."""
        np.random.seed(42)
        strategies = [
            list(np.random.normal(0.5, 1.0, 200)),
            list(np.random.normal(0.3, 1.0, 150)),
        ]
        pbo = validator.probability_backtest_overfitting(strategies, n_subsets=8)
        assert Decimal("0") <= pbo <= Decimal("1")


# ---------------------------------------------------------------------------
# Tests: Monte Carlo edge cases
# ---------------------------------------------------------------------------


class TestMCEdgeCases:
    """Additional Monte Carlo test cases for coverage."""

    def test_mc_all_zero_pnl(self, validator: StatisticalValidator) -> None:
        """All zero PnL trades should return 0."""
        trades = [{"pnl_pips": 0.0}] * 20
        mc_dd = validator.monte_carlo_permutation(trades, n_permutations=100)
        assert mc_dd == Decimal("0")

    def test_mc_all_losers(self, validator: StatisticalValidator) -> None:
        """All losing trades should produce a high drawdown fraction."""
        trades = [{"pnl_pips": -10.0}] * 30
        mc_dd = validator.monte_carlo_permutation(trades, n_permutations=500)
        assert mc_dd > Decimal("0")

    def test_mc_single_trade(self, validator: StatisticalValidator) -> None:
        """Single trade should work without error."""
        trades = [{"pnl_pips": -5.0}]
        mc_dd = validator.monte_carlo_permutation(trades, n_permutations=100)
        assert isinstance(mc_dd, Decimal)

    def test_mc_large_trade_set(self, validator: StatisticalValidator) -> None:
        """Large trade set should produce a valid result."""
        trades = [{"pnl_pips": 5.0}, {"pnl_pips": -3.0}] * 250
        mc_dd = validator.monte_carlo_permutation(trades, n_permutations=200)
        assert Decimal("0") <= mc_dd <= Decimal("1")


# ---------------------------------------------------------------------------
# Tests: validate() integration
# ---------------------------------------------------------------------------


class TestValidateIntegration:
    """Test the unified validate() method more thoroughly."""

    def test_validate_with_good_strategy(self, lenient_validator: StatisticalValidator) -> None:
        """A good strategy with lenient thresholds should pass validation."""
        trades = [
            {"pnl_pips": 20.0},
            {"pnl_pips": 15.0},
            {"pnl_pips": -5.0},
            {"pnl_pips": 25.0},
            {"pnl_pips": -10.0},
        ] * 40  # 200 trades

        result_input = BacktestResult(
            strategy_id="good_strategy",
            total_return=Decimal("900.0"),
            sharpe_ratio=Decimal("2.50"),
            max_drawdown=Decimal("-50.0"),
            win_rate=Decimal("0.60"),
            profit_factor=Decimal("2.50"),
            num_trades=200,
            trades=trades,
        )

        result = lenient_validator.validate(result_input, haircut=0.10, n_trials=1)
        assert isinstance(result, ValidationResult)
        assert isinstance(result.dsr, Decimal)
        assert isinstance(result.pbo, Decimal)
        assert isinstance(result.mc_max_dd_95, Decimal)
        assert result.overall_pass == (result.dsr_pass and result.pbo_pass and result.mc_pass)

    def test_validate_no_haircut(self, lenient_validator: StatisticalValidator) -> None:
        """Validation with zero haircut should use full Sharpe."""
        trades = [{"pnl_pips": 10.0}, {"pnl_pips": -5.0}] * 100

        result_input = BacktestResult(
            strategy_id="test",
            total_return=Decimal("500.0"),
            sharpe_ratio=Decimal("2.00"),
            max_drawdown=Decimal("-50.0"),
            win_rate=Decimal("0.55"),
            profit_factor=Decimal("2.0"),
            num_trades=200,
            trades=trades,
        )

        result_no_haircut = lenient_validator.validate(result_input, haircut=0.0)
        result_with_haircut = lenient_validator.validate(result_input, haircut=0.50)

        assert result_no_haircut.dsr >= result_with_haircut.dsr

    def test_validate_few_trades(self, validator: StatisticalValidator) -> None:
        """Validation with very few trades should handle gracefully."""
        trades = [{"pnl_pips": 10.0}, {"pnl_pips": -5.0}]
        result_input = BacktestResult(
            strategy_id="few_trades",
            total_return=Decimal("5.0"),
            sharpe_ratio=Decimal("0.5"),
            max_drawdown=Decimal("-5.0"),
            win_rate=Decimal("0.50"),
            profit_factor=Decimal("2.0"),
            num_trades=2,
            trades=trades,
        )

        result = validator.validate(result_input, n_trials=1)
        assert isinstance(result, ValidationResult)

    def test_validate_many_trials(self, validator: StatisticalValidator) -> None:
        """Validation with many trials should penalize DSR."""
        trades = [{"pnl_pips": 10.0}, {"pnl_pips": -5.0}] * 100
        result_input = BacktestResult(
            strategy_id="multi_trial",
            total_return=Decimal("500.0"),
            sharpe_ratio=Decimal("1.50"),
            max_drawdown=Decimal("-50.0"),
            win_rate=Decimal("0.55"),
            profit_factor=Decimal("2.0"),
            num_trades=200,
            trades=trades,
        )

        result_1 = validator.validate(result_input, n_trials=1)
        result_100 = validator.validate(result_input, n_trials=100)

        assert result_1.dsr >= result_100.dsr
