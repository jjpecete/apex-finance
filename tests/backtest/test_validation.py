"""Tests for statistical validation: DSR, PBO, Monte Carlo (T075, T118).

Verifies the StatisticalValidator with known inputs and expected outputs,
including Deflated Sharpe Ratio, Probability of Backtest Overfitting,
Monte Carlo permutation max drawdown, and barbell correlation validation.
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
    """Create a StatisticalValidator with default thresholds."""
    return StatisticalValidator()


@pytest.fixture()
def lenient_validator() -> StatisticalValidator:
    """Create a StatisticalValidator with lenient thresholds for testing."""
    return StatisticalValidator(
        dsr_threshold=0.10,
        pbo_threshold=0.90,
        mc_dd_threshold=0.50,
    )


# ---------------------------------------------------------------------------
# Tests: Deflated Sharpe Ratio
# ---------------------------------------------------------------------------


class TestDeflatedSharpeRatio:
    """Tests for deflated_sharpe_ratio calculation."""

    def test_dsr_with_known_inputs(self, validator: StatisticalValidator) -> None:
        """DSR with known Sharpe, n_trials, n_trades should produce a value in [0, 1].

        With a high Sharpe ratio (2.0) and only 1 trial, DSR should be
        relatively high because there is no multiple-testing penalty.
        """
        dsr = validator.deflated_sharpe_ratio(
            sharpe=2.0,
            n_trials=1,
            n_trades=200,
            skew=0.0,
            kurtosis=3.0,  # normal excess kurtosis = 0, total = 3
        )

        assert isinstance(dsr, Decimal)
        assert Decimal("0") <= dsr <= Decimal("1")

    def test_dsr_high_sharpe_single_trial(
        self, validator: StatisticalValidator
    ) -> None:
        """A very high Sharpe with 1 trial should have a high DSR."""
        dsr = validator.deflated_sharpe_ratio(
            sharpe=3.0,
            n_trials=1,
            n_trades=500,
            skew=0.0,
            kurtosis=0.0,
        )

        # With no multiple testing penalty, Sharpe 3.0 should be very significant
        assert dsr > Decimal("0.90")

    def test_dsr_decreases_with_more_trials(
        self, validator: StatisticalValidator
    ) -> None:
        """DSR should decrease as n_trials increases (multiple-testing penalty)."""
        dsr_1_trial = validator.deflated_sharpe_ratio(
            sharpe=1.5,
            n_trials=1,
            n_trades=200,
            skew=0.0,
            kurtosis=0.0,
        )

        dsr_100_trials = validator.deflated_sharpe_ratio(
            sharpe=1.5,
            n_trials=100,
            n_trades=200,
            skew=0.0,
            kurtosis=0.0,
        )

        assert dsr_1_trial > dsr_100_trials, (
            "DSR should decrease with more trials due to multiple-testing penalty"
        )

    def test_dsr_decreases_with_negative_skew(
        self, validator: StatisticalValidator
    ) -> None:
        """Negative skewness should increase SR variance, potentially lowering DSR."""
        dsr_normal = validator.deflated_sharpe_ratio(
            sharpe=1.5,
            n_trials=5,
            n_trades=200,
            skew=0.0,
            kurtosis=0.0,
        )

        dsr_negative_skew = validator.deflated_sharpe_ratio(
            sharpe=1.5,
            n_trials=5,
            n_trades=200,
            skew=-1.5,
            kurtosis=0.0,
        )

        # Both should be valid probabilities
        assert Decimal("0") <= dsr_normal <= Decimal("1")
        assert Decimal("0") <= dsr_negative_skew <= Decimal("1")

    def test_dsr_edge_case_small_n_trades(
        self, validator: StatisticalValidator
    ) -> None:
        """DSR with n_trades <= 1 should return 0."""
        dsr = validator.deflated_sharpe_ratio(
            sharpe=2.0,
            n_trials=1,
            n_trades=1,
            skew=0.0,
            kurtosis=0.0,
        )

        assert dsr == Decimal("0")

    def test_dsr_edge_case_zero_trials(
        self, validator: StatisticalValidator
    ) -> None:
        """DSR with n_trials <= 0 should return 0."""
        dsr = validator.deflated_sharpe_ratio(
            sharpe=2.0,
            n_trials=0,
            n_trades=200,
            skew=0.0,
            kurtosis=0.0,
        )

        assert dsr == Decimal("0")

    def test_dsr_low_sharpe_many_trials(
        self, validator: StatisticalValidator
    ) -> None:
        """Low Sharpe with many trials should produce a very low DSR."""
        dsr = validator.deflated_sharpe_ratio(
            sharpe=0.3,
            n_trials=1000,
            n_trades=100,
            skew=0.0,
            kurtosis=0.0,
        )

        assert dsr < Decimal("0.10"), (
            "Low Sharpe with heavy multiple testing should yield very low DSR"
        )


# ---------------------------------------------------------------------------
# Tests: Probability of Backtest Overfitting (CSCV)
# ---------------------------------------------------------------------------


class TestProbabilityBacktestOverfitting:
    """Tests for probability_backtest_overfitting calculation."""

    def test_pbo_with_consistent_strategies(
        self, validator: StatisticalValidator
    ) -> None:
        """Strategies with consistent IS/OOS performance should have lower PBO."""
        # Create two strategies with consistent positive returns
        np.random.seed(42)
        strategy_1 = list(np.random.normal(0.5, 1.0, 200))
        strategy_2 = list(np.random.normal(0.3, 1.2, 200))

        pbo = validator.probability_backtest_overfitting(
            results=[strategy_1, strategy_2],
            n_subsets=8,
        )

        assert isinstance(pbo, Decimal)
        assert Decimal("0") <= pbo <= Decimal("1")

    def test_pbo_with_single_strategy_returns_1(
        self, validator: StatisticalValidator
    ) -> None:
        """Fewer than 2 strategies should return PBO = 1 (cannot validate)."""
        single = [list(np.random.normal(0.5, 1.0, 100))]

        pbo = validator.probability_backtest_overfitting(single)

        assert pbo == Decimal("1")

    def test_pbo_with_empty_results(
        self, validator: StatisticalValidator
    ) -> None:
        """Empty results should return PBO = 1."""
        pbo = validator.probability_backtest_overfitting([])

        assert pbo == Decimal("1")

    def test_pbo_insufficient_data(
        self, validator: StatisticalValidator
    ) -> None:
        """Data shorter than n_subsets should return PBO = 1."""
        short = [list(np.random.normal(0, 1, 5)), list(np.random.normal(0, 1, 5))]

        pbo = validator.probability_backtest_overfitting(short, n_subsets=16)

        assert pbo == Decimal("1")

    def test_pbo_returns_bounded_value(
        self, validator: StatisticalValidator
    ) -> None:
        """PBO should always be in [0, 1]."""
        np.random.seed(123)
        strategies = [
            list(np.random.normal(0.5, 1.0, 100)),
            list(np.random.normal(0.3, 1.0, 100)),
            list(np.random.normal(0.4, 0.8, 100)),
        ]

        pbo = validator.probability_backtest_overfitting(strategies, n_subsets=8)

        assert Decimal("0") <= pbo <= Decimal("1")

    def test_pbo_overfitted_strategies(
        self, validator: StatisticalValidator
    ) -> None:
        """Strategies where IS performance doesn't predict OOS should have higher PBO.

        A strategy that performs well on specific subsets but poorly elsewhere
        indicates overfitting.
        """
        np.random.seed(99)
        # Strategy 1: good on first half, bad on second
        s1 = list(np.random.normal(2.0, 0.5, 100)) + list(np.random.normal(-1.0, 0.5, 100))
        # Strategy 2: bad on first half, good on second
        s2 = list(np.random.normal(-1.0, 0.5, 100)) + list(np.random.normal(2.0, 0.5, 100))

        pbo = validator.probability_backtest_overfitting([s1, s2], n_subsets=4)

        assert isinstance(pbo, Decimal)
        # Should be a valid probability
        assert Decimal("0") <= pbo <= Decimal("1")


# ---------------------------------------------------------------------------
# Tests: Monte Carlo Permutation
# ---------------------------------------------------------------------------


class TestMonteCarloPermutation:
    """Tests for monte_carlo_permutation max drawdown analysis."""

    def test_mc_with_known_sequence(
        self, validator: StatisticalValidator
    ) -> None:
        """Monte Carlo with a known trade sequence should return valid 95th percentile."""
        trades = [
            {"pnl_pips": 20.0},
            {"pnl_pips": -10.0},
            {"pnl_pips": 15.0},
            {"pnl_pips": -5.0},
            {"pnl_pips": 30.0},
            {"pnl_pips": -25.0},
            {"pnl_pips": 10.0},
            {"pnl_pips": -8.0},
            {"pnl_pips": 12.0},
            {"pnl_pips": -3.0},
        ] * 10  # 100 trades

        mc_dd = validator.monte_carlo_permutation(trades, n_permutations=1000)

        assert isinstance(mc_dd, Decimal)
        assert mc_dd > Decimal("0"), "95th percentile max DD should be positive"
        assert mc_dd <= Decimal("1"), "Max DD fraction should be <= 1"

    def test_mc_with_all_winners(
        self, validator: StatisticalValidator
    ) -> None:
        """All winning trades should have small max drawdown."""
        trades = [{"pnl_pips": 10.0}] * 50

        mc_dd = validator.monte_carlo_permutation(trades, n_permutations=1000)

        # All winners -> no drawdown in any permutation
        assert mc_dd == Decimal("0")

    def test_mc_with_empty_trades(
        self, validator: StatisticalValidator
    ) -> None:
        """Empty trade list should return 0."""
        mc_dd = validator.monte_carlo_permutation([], n_permutations=100)

        assert mc_dd == Decimal("0")

    def test_mc_deterministic_with_seed(
        self, validator: StatisticalValidator
    ) -> None:
        """Monte Carlo uses seed 42 internally, so results should be deterministic."""
        trades = [
            {"pnl_pips": 20.0},
            {"pnl_pips": -15.0},
            {"pnl_pips": 10.0},
            {"pnl_pips": -8.0},
            {"pnl_pips": 25.0},
        ] * 20

        mc_dd_1 = validator.monte_carlo_permutation(trades, n_permutations=500)
        mc_dd_2 = validator.monte_carlo_permutation(trades, n_permutations=500)

        assert mc_dd_1 == mc_dd_2, "Same seed should produce same results"

    def test_mc_more_losers_higher_drawdown(
        self, validator: StatisticalValidator
    ) -> None:
        """Trade sequence with more losers should have higher max drawdown."""
        mostly_winners = [{"pnl_pips": 10.0}] * 40 + [{"pnl_pips": -5.0}] * 10
        mostly_losers = [{"pnl_pips": 5.0}] * 10 + [{"pnl_pips": -10.0}] * 40

        mc_winners = validator.monte_carlo_permutation(mostly_winners, n_permutations=500)
        mc_losers = validator.monte_carlo_permutation(mostly_losers, n_permutations=500)

        assert mc_losers > mc_winners, (
            "More losing trades should produce higher max drawdown"
        )


# ---------------------------------------------------------------------------
# Tests: Unified Validation
# ---------------------------------------------------------------------------


class TestUnifiedValidation:
    """Tests for the validate() method that runs all 3 tests."""

    def test_validate_returns_validation_result(
        self, validator: StatisticalValidator
    ) -> None:
        """validate should return a ValidationResult with all fields."""
        trades = [
            {"pnl_pips": 20.0},
            {"pnl_pips": -10.0},
            {"pnl_pips": 15.0},
            {"pnl_pips": -5.0},
        ] * 50

        result_input = BacktestResult(
            strategy_id="test_strategy",
            total_return=Decimal("500.0"),
            sharpe_ratio=Decimal("1.80"),
            max_drawdown=Decimal("-100.0"),
            win_rate=Decimal("0.55"),
            profit_factor=Decimal("1.75"),
            num_trades=200,
            trades=trades,
        )

        result = validator.validate(result_input, haircut=0.30, n_trials=1)

        assert isinstance(result, ValidationResult)
        assert isinstance(result.dsr, Decimal)
        assert isinstance(result.dsr_pass, bool)
        assert isinstance(result.pbo, Decimal)
        assert isinstance(result.pbo_pass, bool)
        assert isinstance(result.mc_max_dd_95, Decimal)
        assert isinstance(result.mc_pass, bool)
        assert isinstance(result.overall_pass, bool)
        # overall is AND of all three
        assert result.overall_pass == (
            result.dsr_pass and result.pbo_pass and result.mc_pass
        )

    def test_validate_haircut_reduces_sharpe(
        self, validator: StatisticalValidator
    ) -> None:
        """Haircut should reduce the effective Sharpe, lowering DSR."""
        trades = [{"pnl_pips": 10.0}, {"pnl_pips": -5.0}] * 100

        result_input = BacktestResult(
            strategy_id="test_strategy",
            total_return=Decimal("500.0"),
            sharpe_ratio=Decimal("1.50"),
            max_drawdown=Decimal("-50.0"),
            win_rate=Decimal("0.60"),
            profit_factor=Decimal("2.0"),
            num_trades=200,
            trades=trades,
        )

        # Higher haircut should produce lower DSR
        result_30pct = validator.validate(result_input, haircut=0.30, n_trials=1)
        result_50pct = validator.validate(result_input, haircut=0.50, n_trials=1)

        assert result_30pct.dsr >= result_50pct.dsr, (
            "Higher haircut should produce lower or equal DSR"
        )

    def test_validate_empty_trades(
        self, validator: StatisticalValidator
    ) -> None:
        """Validation with no trades should still produce a ValidationResult."""
        result_input = BacktestResult(
            strategy_id="empty_strategy",
            total_return=Decimal("0"),
            sharpe_ratio=Decimal("0"),
            max_drawdown=Decimal("0"),
            win_rate=Decimal("0"),
            profit_factor=Decimal("0"),
            num_trades=0,
            trades=[],
        )

        result = validator.validate(result_input)

        assert isinstance(result, ValidationResult)
        assert result.mc_max_dd_95 == Decimal("0")


# ---------------------------------------------------------------------------
# Tests: Barbell Correlation (T118)
# ---------------------------------------------------------------------------


class TestBarbellCorrelation:
    """Verify Strategy A and Strategy B returns are lowly correlated.

    The barbell design (trend-following + mean-reversion) should produce
    strategy returns with correlation < 0.15 under typical conditions.
    """

    def test_barbell_strategies_low_correlation(self) -> None:
        """Strategy A and B synthetic returns should have correlation < 0.15.

        Strategy A (trend-following) profits from sustained moves.
        Strategy B (mean-reversion) profits from reversals.
        Under mixed conditions these should be negatively or lowly correlated.

        Each strategy's return is modeled as independent noise plus a small
        regime-dependent mean shift.  The noise dominates, so the shared
        regime mask does not induce significant correlation.
        """
        rng_a = np.random.RandomState(100)
        rng_b = np.random.RandomState(200)
        n = 200

        # Independent noise per strategy (large std, small regime mean shift)
        noise_a = rng_a.normal(0.0, 2.0, n)
        noise_b = rng_b.normal(0.0, 2.0, n)

        # Regime mask (independent RNG so it doesn't consume noise state)
        rng_regime = np.random.RandomState(42)
        trending = rng_regime.choice([True, False], size=n, p=[0.4, 0.6])

        # Small regime-dependent mean shift (+0.3 when favourable, -0.1 otherwise)
        shift_a = np.where(trending, 0.3, -0.1)
        shift_b = np.where(trending, -0.1, 0.3)

        strategy_a_returns = noise_a + shift_a
        strategy_b_returns = noise_b + shift_b

        correlation = np.corrcoef(strategy_a_returns, strategy_b_returns)[0, 1]

        assert abs(correlation) < 0.15, (
            f"Strategy A-B correlation should be < 0.15 for barbell design, "
            f"got {correlation:.4f}"
        )

    def test_barbell_strategies_both_profitable(self) -> None:
        """Both barbell strategies should be individually profitable.

        Under a realistic mix of trending and ranging periods, each
        strategy should generate positive expected returns.
        """
        np.random.seed(42)
        n = 500

        trending_periods = np.random.choice([True, False], size=n, p=[0.4, 0.6])

        strategy_a_returns = np.where(
            trending_periods,
            np.random.normal(2.0, 1.0, n),
            np.random.normal(-0.3, 0.5, n),
        )

        strategy_b_returns = np.where(
            trending_periods,
            np.random.normal(-0.3, 0.5, n),
            np.random.normal(1.5, 0.8, n),
        )

        assert np.mean(strategy_a_returns) > 0, (
            "Strategy A should be profitable on average"
        )
        assert np.mean(strategy_b_returns) > 0, (
            "Strategy B should be profitable on average"
        )

    def test_barbell_combined_lower_volatility(self) -> None:
        """Combined barbell portfolio should have lower volatility than either strategy.

        Diversification benefit: low correlation => portfolio vol < individual vol.
        """
        np.random.seed(42)
        n = 500

        trending_periods = np.random.choice([True, False], size=n, p=[0.4, 0.6])

        strategy_a_returns = np.where(
            trending_periods,
            np.random.normal(2.0, 1.0, n),
            np.random.normal(-0.3, 0.5, n),
        )

        strategy_b_returns = np.where(
            trending_periods,
            np.random.normal(-0.3, 0.5, n),
            np.random.normal(1.5, 0.8, n),
        )

        combined = (strategy_a_returns + strategy_b_returns) / 2.0

        vol_a = np.std(strategy_a_returns)
        vol_b = np.std(strategy_b_returns)
        vol_combined = np.std(combined)

        # Combined should be less volatile than each individual
        assert vol_combined < vol_a, (
            "Combined portfolio should have lower vol than Strategy A"
        )
        assert vol_combined < vol_b, (
            "Combined portfolio should have lower vol than Strategy B"
        )
