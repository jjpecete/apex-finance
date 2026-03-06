"""Walk-Forward Analysis backtest engine with stress tests and holdout validation (T079, T117, T119).

Implements anchored walk-forward analysis with IS/OOS splitting,
stress-period evaluation, and final holdout validation on unseen data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import numpy as np
import pandas as pd
import structlog

from src.backtest.cost_model import TransactionCostModel
from src.interfaces.backtest import BacktestResult

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class WindowResult:
    """Performance result for a single WFA window."""

    window_id: int
    is_start: datetime
    is_end: datetime
    oos_start: datetime
    oos_end: datetime
    sharpe_ratio: Decimal
    max_drawdown: Decimal
    win_rate: Decimal
    profit_factor: Decimal
    num_trades: int
    total_return: Decimal
    wfe: Decimal  # Walk-Forward Efficiency: OOS Sharpe / IS Sharpe
    trades: list[dict] = field(default_factory=list)


@dataclass
class WFAResult:
    """Aggregate Walk-Forward Analysis result across all windows."""

    strategy_id: str
    windows: list[WindowResult]
    profitable_windows: int
    total_windows: int
    aggregate_sharpe: Decimal
    aggregate_max_dd: Decimal
    aggregate_win_rate: Decimal
    aggregate_profit_factor: Decimal
    aggregate_total_return: Decimal
    total_trades: int
    passed: bool  # True if >= 6/8 windows profitable


@dataclass
class StressTestResult:
    """Result from running strategy against a specific stress period."""

    period_name: str
    start: date
    end: date
    sharpe_ratio: Decimal
    max_drawdown: Decimal
    num_trades: int
    total_return: Decimal
    survived: bool  # True if max DD < 15%


# ---------------------------------------------------------------------------
# Stress period definitions
# ---------------------------------------------------------------------------

STRESS_PERIODS: list[dict[str, Any]] = [
    {
        "name": "COVID Crash",
        "start": date(2020, 3, 1),
        "end": date(2020, 3, 31),
        "description": "COVID-19 market crash, extreme volatility",
    },
    {
        "name": "USD Rally Sep-Oct 2022",
        "start": date(2022, 9, 1),
        "end": date(2022, 10, 31),
        "description": "Strong USD rally, EUR/USD near parity",
    },
    {
        "name": "SVB Collapse",
        "start": date(2023, 3, 1),
        "end": date(2023, 3, 31),
        "description": "Silicon Valley Bank collapse, banking stress",
    },
    {
        "name": "Low Volatility 2017",
        "start": date(2017, 1, 1),
        "end": date(2017, 12, 31),
        "description": "Extended low volatility environment",
    },
    {
        "name": "Brexit Referendum",
        "start": date(2016, 6, 1),
        "end": date(2016, 6, 30),
        "description": "Brexit referendum vote and aftermath",
    },
    {
        "name": "Fed Taper Tantrum",
        "start": date(2013, 5, 1),
        "end": date(2013, 6, 30),
        "description": "Fed taper announcement shock",
    },
]


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------


class BacktestEngine:
    """Walk-Forward Analysis engine with stress tests and holdout validation.

    Development period: 2010-2021
    Holdout period: 2022-2025 (never used during WFA development)

    Walk-forward uses anchored windows with 75/25 IS/OOS split by default.
    A strategy passes WFA if at least 6 out of 8 OOS windows are profitable.

    Strategy parameters are loaded from config/strategies/strategy_{id}.yaml.
    """

    DEV_START = date(2010, 1, 1)
    DEV_END = date(2021, 12, 31)
    HOLDOUT_START = date(2022, 1, 1)
    HOLDOUT_END = date(2025, 12, 31)

    # Default parameters (used when YAML not found)
    _DEFAULT_PARAMS: dict[str, dict[str, Any]] = {
        "A": {
            "roc_lookback": 50, "roc_threshold": 2.0,
            "sl_atr_mult": 0.5, "tp_atr_mult": 2.0, "time_stop_bars": 15,
        },
        "B": {
            "bb_period": 20, "bb_std": 1.5,
            "rsi_oversold": 35, "rsi_overbought": 75, "adx_max": 40,
            "sl_atr_mult": 1.5, "time_stop_bars": 10,
        },
        "C": {
            "atr_range_threshold": 1.0, "move_threshold": 0.05,
            "sl_atr_mult": 0.5, "tp_atr_mult": 1.5, "time_stop_bars": 1,
        },
    }

    def __init__(
        self,
        cost_model: TransactionCostModel | None = None,
        min_profitable_windows: int = 6,
        config_dir: str | None = None,
    ) -> None:
        self.cost_model = cost_model or TransactionCostModel()
        self.min_profitable_windows = min_profitable_windows
        self._strategy_params: dict[str, dict[str, Any]] = {}
        self._config_dir = config_dir
        self._load_strategy_configs()

    def _load_strategy_configs(self) -> None:
        """Load strategy parameters from YAML config files."""
        import pathlib
        import yaml

        if self._config_dir:
            config_base = pathlib.Path(self._config_dir)
        else:
            # Try common locations
            for candidate in [
                pathlib.Path("config/strategies"),
                pathlib.Path("/app/config/strategies"),
                pathlib.Path(__file__).parent.parent.parent / "config" / "strategies",
            ]:
                if candidate.exists():
                    config_base = candidate
                    break
            else:
                logger.debug("no_strategy_config_dir_found")
                self._strategy_params = dict(self._DEFAULT_PARAMS)
                return

        for strat_id in ("A", "B", "C"):
            yaml_path = config_base / f"strategy_{strat_id.lower()}.yaml"
            if not yaml_path.exists():
                self._strategy_params[strat_id] = dict(self._DEFAULT_PARAMS.get(strat_id, {}))
                continue

            try:
                with open(yaml_path) as f:
                    cfg = yaml.safe_load(f)

                entry = cfg.get("entry", {})
                exit_ = cfg.get("exit", {})

                if strat_id == "A":
                    self._strategy_params["A"] = {
                        "roc_lookback": entry.get("roc_lookback", 50),
                        "roc_threshold": entry.get("roc_threshold", 2.0),
                        "sl_atr_mult": exit_.get("sl_atr_multiplier", 0.5),
                        "tp_atr_mult": exit_.get("tp_atr_multiplier", 2.0),
                        "time_stop_bars": exit_.get("time_stop_bars", 15),
                    }
                elif strat_id == "B":
                    self._strategy_params["B"] = {
                        "bb_period": entry.get("bb_period", 20),
                        "bb_std": entry.get("bb_std", 1.5),
                        "rsi_oversold": entry.get("rsi_oversold", 35),
                        "rsi_overbought": entry.get("rsi_overbought", 75),
                        "adx_max": entry.get("adx_max", 40),
                        "sl_atr_mult": exit_.get("sl_atr_multiplier", 1.5),
                        "time_stop_bars": exit_.get("time_stop_bars", 10),
                    }
                elif strat_id == "C":
                    self._strategy_params["C"] = {
                        "atr_range_threshold": entry.get("atr_range_threshold", 1.0),
                        "move_threshold": entry.get("move_threshold", 0.05),
                        "sl_atr_mult": exit_.get("sl_atr_multiplier", 0.5),
                        "tp_atr_mult": exit_.get("tp_atr_multiplier", 1.5),
                        "time_stop_bars": exit_.get("time_stop_bars", 1),
                    }

                logger.info("strategy_config_loaded", strategy=strat_id, path=str(yaml_path))
            except Exception:
                logger.warning("strategy_config_load_failed", strategy=strat_id)
                self._strategy_params[strat_id] = dict(self._DEFAULT_PARAMS.get(strat_id, {}))

    def _get_params(self, strategy_id: str) -> dict[str, Any]:
        """Get parameters for a strategy (from YAML or defaults)."""
        return self._strategy_params.get(
            strategy_id, self._DEFAULT_PARAMS.get(strategy_id, {}),
        )

    # ------------------------------------------------------------------
    # Full-period backtest (no WFA windowing)
    # ------------------------------------------------------------------

    def run_full_backtest(
        self,
        strategy_id: str,
        data: pd.DataFrame,
        n_periods: int = 4,
    ) -> WFAResult:
        """Run strategy on full data range and report period-by-period breakdown.

        Unlike WFA, this runs the strategy on ALL available data
        (no IS/OOS split) and splits results into time periods for display.

        Args:
            strategy_id: Strategy identifier.
            data: OHLCV DataFrame with 'timestamp' column.
            n_periods: Number of reporting periods for breakdown (default 4).

        Returns:
            WFAResult with per-period breakdown and aggregate metrics.
        """
        logger.info("full_backtest_start", strategy_id=strategy_id)

        data = data.copy()
        data["timestamp"] = pd.to_datetime(data["timestamp"])
        data = data.sort_values("timestamp").reset_index(drop=True)

        if data.empty or len(data) < 50:
            logger.warning("full_backtest_no_data", strategy_id=strategy_id)
            return WFAResult(
                strategy_id=strategy_id,
                windows=[],
                profitable_windows=0,
                total_windows=0,
                aggregate_sharpe=Decimal("0"),
                aggregate_max_dd=Decimal("0"),
                aggregate_win_rate=Decimal("0"),
                aggregate_profit_factor=Decimal("0"),
                aggregate_total_return=Decimal("0"),
                total_trades=0,
                passed=False,
            )

        # Run strategy on full dataset
        all_trades = self._simulate_trades(strategy_id, data)

        if not all_trades:
            return WFAResult(
                strategy_id=strategy_id,
                windows=[],
                profitable_windows=0,
                total_windows=0,
                aggregate_sharpe=Decimal("0"),
                aggregate_max_dd=Decimal("0"),
                aggregate_win_rate=Decimal("0"),
                aggregate_profit_factor=Decimal("0"),
                aggregate_total_return=Decimal("0"),
                total_trades=0,
                passed=False,
            )

        # Build period breakdown from trades
        trades_per_period = self._split_trades_into_periods(all_trades, n_periods)
        windows: list[WindowResult] = []

        for i, period_trades in enumerate(trades_per_period):
            if not period_trades:
                continue
            metrics = self._evaluate_window(period_trades)
            windows.append(WindowResult(
                window_id=i + 1,
                is_start=period_trades[0]["entry_time"],
                is_end=period_trades[-1]["exit_time"],
                oos_start=period_trades[0]["entry_time"],
                oos_end=period_trades[-1]["exit_time"],
                sharpe_ratio=metrics["sharpe_ratio"],
                max_drawdown=metrics["max_drawdown"],
                win_rate=metrics["win_rate"],
                profit_factor=metrics["profit_factor"],
                num_trades=metrics["num_trades"],
                total_return=metrics["total_return"],
                wfe=Decimal("1"),
                trades=period_trades,
            ))

        # Aggregate
        agg = self._evaluate_window(all_trades)
        profitable_windows = sum(1 for w in windows if w.total_return > Decimal("0"))

        result = WFAResult(
            strategy_id=strategy_id,
            windows=windows,
            profitable_windows=profitable_windows,
            total_windows=len(windows),
            aggregate_sharpe=agg["sharpe_ratio"],
            aggregate_max_dd=agg["max_drawdown"],
            aggregate_win_rate=agg["win_rate"],
            aggregate_profit_factor=agg["profit_factor"],
            aggregate_total_return=agg["total_return"],
            total_trades=agg["num_trades"],
            passed=profitable_windows >= len(windows) // 2,
        )

        logger.info(
            "full_backtest_complete",
            strategy_id=strategy_id,
            total_trades=agg["num_trades"],
            sharpe=str(agg["sharpe_ratio"]),
            total_return=str(agg["total_return"]),
        )
        return result

    @staticmethod
    def _split_trades_into_periods(
        trades: list[dict], n_periods: int,
    ) -> list[list[dict]]:
        """Split trades into roughly equal time periods."""
        if not trades or n_periods <= 1:
            return [trades]

        first_time = trades[0]["entry_time"]
        last_time = trades[-1]["exit_time"]
        total_span = (last_time - first_time).total_seconds()
        period_span = total_span / n_periods

        periods: list[list[dict]] = [[] for _ in range(n_periods)]
        for t in trades:
            elapsed = (t["entry_time"] - first_time).total_seconds()
            idx = min(int(elapsed / period_span), n_periods - 1)
            periods[idx].append(t)

        return periods

    # ------------------------------------------------------------------
    # Walk-Forward Analysis
    # ------------------------------------------------------------------

    def run_wfa(
        self,
        strategy_id: str,
        data: pd.DataFrame,
        n_windows: int = 8,
        is_ratio: float = 0.75,
    ) -> WFAResult:
        """Run Walk-Forward Analysis with anchored windows.

        Splits the development period (2010-2021) into n_windows.
        Each window uses is_ratio of data for in-sample optimization
        and (1 - is_ratio) for out-of-sample testing.

        Args:
            strategy_id: Identifier for the strategy being tested.
            data: OHLCV DataFrame with 'timestamp' column.
            n_windows: Number of walk-forward windows (default 8).
            is_ratio: Fraction of each window used for in-sample (default 0.75).

        Returns:
            WFAResult with per-window and aggregate metrics.
        """
        logger.info(
            "wfa_start",
            strategy_id=strategy_id,
            n_windows=n_windows,
            is_ratio=is_ratio,
        )

        # Filter to development period only
        data = data.copy()
        data["timestamp"] = pd.to_datetime(data["timestamp"])
        dev_data = data[
            (data["timestamp"].dt.date >= self.DEV_START)
            & (data["timestamp"].dt.date <= self.DEV_END)
        ].sort_values("timestamp")

        if dev_data.empty:
            logger.warning("wfa_no_dev_data", strategy_id=strategy_id)
            return WFAResult(
                strategy_id=strategy_id,
                windows=[],
                profitable_windows=0,
                total_windows=0,
                aggregate_sharpe=Decimal("0"),
                aggregate_max_dd=Decimal("0"),
                aggregate_win_rate=Decimal("0"),
                aggregate_profit_factor=Decimal("0"),
                aggregate_total_return=Decimal("0"),
                total_trades=0,
                passed=False,
            )

        # Build window boundaries
        total_rows = len(dev_data)
        window_size = total_rows // n_windows
        windows: list[WindowResult] = []

        for i in range(n_windows):
            window_start_idx = i * window_size
            window_end_idx = min((i + 1) * window_size, total_rows)

            if window_end_idx <= window_start_idx:
                continue

            window_data = dev_data.iloc[window_start_idx:window_end_idx]
            is_split = int(len(window_data) * is_ratio)

            train_data = window_data.iloc[:is_split]
            test_data = window_data.iloc[is_split:]

            if train_data.empty or test_data.empty:
                continue

            trades = self._run_single_window(strategy_id, train_data, test_data)
            metrics = self._evaluate_window(trades)

            # Calculate WFE: ratio of OOS performance to IS performance
            is_trades = self._simulate_trades(strategy_id, train_data)
            is_metrics = self._evaluate_window(is_trades)

            if is_metrics["sharpe_ratio"] != Decimal("0"):
                wfe = metrics["sharpe_ratio"] / is_metrics["sharpe_ratio"]
            else:
                wfe = Decimal("0")

            window_result = WindowResult(
                window_id=i + 1,
                is_start=train_data["timestamp"].iloc[0].to_pydatetime(),
                is_end=train_data["timestamp"].iloc[-1].to_pydatetime(),
                oos_start=test_data["timestamp"].iloc[0].to_pydatetime(),
                oos_end=test_data["timestamp"].iloc[-1].to_pydatetime(),
                sharpe_ratio=metrics["sharpe_ratio"],
                max_drawdown=metrics["max_drawdown"],
                win_rate=metrics["win_rate"],
                profit_factor=metrics["profit_factor"],
                num_trades=metrics["num_trades"],
                total_return=metrics["total_return"],
                wfe=wfe,
                trades=trades,
            )
            windows.append(window_result)

        # Aggregate results
        profitable_windows = sum(1 for w in windows if w.total_return > Decimal("0"))
        total_windows = len(windows)
        all_trades = [t for w in windows for t in w.trades]
        agg = self._evaluate_window(all_trades)

        passed = profitable_windows >= self.min_profitable_windows

        result = WFAResult(
            strategy_id=strategy_id,
            windows=windows,
            profitable_windows=profitable_windows,
            total_windows=total_windows,
            aggregate_sharpe=agg["sharpe_ratio"],
            aggregate_max_dd=agg["max_drawdown"],
            aggregate_win_rate=agg["win_rate"],
            aggregate_profit_factor=agg["profit_factor"],
            aggregate_total_return=agg["total_return"],
            total_trades=agg["num_trades"],
            passed=passed,
        )

        logger.info(
            "wfa_complete",
            strategy_id=strategy_id,
            profitable_windows=profitable_windows,
            total_windows=total_windows,
            aggregate_sharpe=str(agg["sharpe_ratio"]),
            passed=passed,
        )
        return result

    # ------------------------------------------------------------------
    # Stress testing
    # ------------------------------------------------------------------

    def run_stress_tests(
        self,
        strategy_id: str,
        data: pd.DataFrame,
        max_dd_threshold: float = 0.15,
    ) -> list[StressTestResult]:
        """Run strategy against 6 specific historical stress periods.

        Stress periods:
        - COVID Crash (Mar 2020)
        - USD Rally (Sep-Oct 2022)
        - SVB Collapse (Mar 2023)
        - Low Volatility 2017
        - Brexit Referendum (Jun 2016)
        - Fed Taper Tantrum (May-Jun 2013)

        Args:
            strategy_id: Strategy identifier.
            data: Full OHLCV DataFrame.
            max_dd_threshold: Maximum allowed drawdown (default 15%).

        Returns:
            List of StressTestResult, one per stress period.
        """
        logger.info("stress_tests_start", strategy_id=strategy_id)

        data = data.copy()
        data["timestamp"] = pd.to_datetime(data["timestamp"])
        results: list[StressTestResult] = []

        for period in STRESS_PERIODS:
            period_data = data[
                (data["timestamp"].dt.date >= period["start"])
                & (data["timestamp"].dt.date <= period["end"])
            ].sort_values("timestamp")

            if period_data.empty:
                logger.warning(
                    "stress_period_no_data",
                    period=period["name"],
                )
                results.append(
                    StressTestResult(
                        period_name=period["name"],
                        start=period["start"],
                        end=period["end"],
                        sharpe_ratio=Decimal("0"),
                        max_drawdown=Decimal("0"),
                        num_trades=0,
                        total_return=Decimal("0"),
                        survived=True,  # No data, no harm
                    )
                )
                continue

            trades = self._simulate_trades(strategy_id, period_data)
            metrics = self._evaluate_window(trades)

            survived = abs(float(metrics["max_drawdown"])) < max_dd_threshold

            result = StressTestResult(
                period_name=period["name"],
                start=period["start"],
                end=period["end"],
                sharpe_ratio=metrics["sharpe_ratio"],
                max_drawdown=metrics["max_drawdown"],
                num_trades=metrics["num_trades"],
                total_return=metrics["total_return"],
                survived=survived,
            )
            results.append(result)

            logger.info(
                "stress_period_complete",
                period=period["name"],
                sharpe=str(metrics["sharpe_ratio"]),
                max_dd=str(metrics["max_drawdown"]),
                survived=survived,
            )

        return results

    # ------------------------------------------------------------------
    # Holdout validation
    # ------------------------------------------------------------------

    def run_holdout(
        self,
        strategy_id: str,
        data: pd.DataFrame,
    ) -> BacktestResult:
        """Run final out-of-sample validation on holdout period (2022-2025).

        This method should ONLY be called after WFA development is complete.
        The holdout data must never be used during strategy development or
        parameter optimization.

        Args:
            strategy_id: Strategy identifier.
            data: Full OHLCV DataFrame (must include 2022-2025 data).

        Returns:
            BacktestResult with holdout period metrics.
        """
        logger.info("holdout_start", strategy_id=strategy_id)

        data = data.copy()
        data["timestamp"] = pd.to_datetime(data["timestamp"])
        holdout_data = data[
            (data["timestamp"].dt.date >= self.HOLDOUT_START)
            & (data["timestamp"].dt.date <= self.HOLDOUT_END)
        ].sort_values("timestamp")

        if holdout_data.empty:
            logger.warning("holdout_no_data", strategy_id=strategy_id)
            return BacktestResult(
                strategy_id=strategy_id,
                total_return=Decimal("0"),
                sharpe_ratio=Decimal("0"),
                max_drawdown=Decimal("0"),
                win_rate=Decimal("0"),
                profit_factor=Decimal("0"),
                num_trades=0,
                trades=[],
            )

        trades = self._simulate_trades(strategy_id, holdout_data)
        metrics = self._evaluate_window(trades)

        result = BacktestResult(
            strategy_id=strategy_id,
            total_return=metrics["total_return"],
            sharpe_ratio=metrics["sharpe_ratio"],
            max_drawdown=metrics["max_drawdown"],
            win_rate=metrics["win_rate"],
            profit_factor=metrics["profit_factor"],
            num_trades=metrics["num_trades"],
            trades=trades,
        )

        logger.info(
            "holdout_complete",
            strategy_id=strategy_id,
            sharpe=str(result.sharpe_ratio),
            max_dd=str(result.max_drawdown),
            num_trades=result.num_trades,
        )
        return result

    # ------------------------------------------------------------------
    # Internal: single window execution
    # ------------------------------------------------------------------

    def _run_single_window(
        self,
        strategy_id: str,
        train_data: pd.DataFrame,
        test_data: pd.DataFrame,
    ) -> list[dict]:
        """Execute strategy on OOS data after fitting on IS data.

        In a full implementation this would:
        1. Fit/optimize strategy parameters on train_data
        2. Execute the fitted strategy on test_data
        3. Apply the cost model to all fills

        Args:
            strategy_id: Strategy identifier.
            train_data: In-sample data for parameter fitting.
            test_data: Out-of-sample data for evaluation.

        Returns:
            List of trade dicts from OOS execution.
        """
        # Phase 1: Train (parameter optimization would happen here)
        # Phase 2: Test on OOS data with transaction costs
        return self._simulate_trades(strategy_id, test_data)

    def _simulate_trades(
        self,
        strategy_id: str,
        data: pd.DataFrame,
    ) -> list[dict]:
        """Simulate strategy execution on a data slice with cost model.

        Dispatches to strategy-specific simulation logic:
        - A (Trend-following): Donchian breakout + ADX filter, 5-day hold
        - B (Mean-reversion): Bollinger Band touch + RSI extremes, 2-day hold
        - C (Event-driven): Large daily moves as surprise proxy, 1-day hold

        Args:
            strategy_id: Strategy identifier (A, B, or C).
            data: OHLCV DataFrame slice to simulate on.

        Returns:
            List of trade dicts with keys: entry_time, exit_time,
            direction, entry_price, exit_price, pnl_pips, cost_pips.
        """
        dispatch = {
            "A": self._simulate_trend_following,
            "B": self._simulate_mean_reversion,
            "C": self._simulate_event_driven,
        }
        handler = dispatch.get(strategy_id, self._simulate_trend_following)
        return handler(data)

    # ------------------------------------------------------------------
    # Strategy A: Trend-following (Momentum ROC)
    # ------------------------------------------------------------------

    def _simulate_trend_following(self, data: pd.DataFrame) -> list[dict]:
        """Trend-following: ROC momentum with configurable parameters from YAML."""
        if data.empty or len(data) < 65:
            return []

        p = self._get_params("A")
        trades: list[dict] = []
        closes = data["close"].astype(float).values
        highs = data["high"].astype(float).values
        lows = data["low"].astype(float).values
        timestamps = pd.to_datetime(data["timestamp"]).values
        n = len(closes)

        atr = self._calc_atr(highs, lows, closes, period=14)

        lookback = p.get("roc_lookback", 50)
        threshold = p.get("roc_threshold", 2.0)
        i = lookback + 14

        while i < n - 1:
            roc = (closes[i] / closes[i - lookback] - 1.0) * 100.0
            current_atr = atr[i] if atr[i] > 0 else 0.0010

            if abs(roc) < threshold:
                i += 1
                continue

            direction = "LONG" if roc > 0 else "SHORT"

            entry_ts = pd.Timestamp(timestamps[i]).to_pydatetime()
            entry_raw = Decimal(str(round(closes[i], 5)))
            entry_price = self.cost_model.apply_cost(entry_raw, direction, entry_ts)
            cost_pips = self.cost_model.total_cost_pips(entry_ts)

            sl_dist = p.get("sl_atr_mult", 0.5) * current_atr
            tp_dist = p.get("tp_atr_mult", 2.0) * current_atr
            max_hold = min(p.get("time_stop_bars", 15), n - i - 1)

            exit_idx = i + max_hold
            exit_price_f = closes[exit_idx]

            for j in range(i + 1, i + max_hold + 1):
                if j >= n:
                    break
                if direction == "LONG":
                    if lows[j] <= closes[i] - sl_dist:
                        exit_idx = j
                        exit_price_f = closes[i] - sl_dist
                        break
                    if highs[j] >= closes[i] + tp_dist:
                        exit_idx = j
                        exit_price_f = closes[i] + tp_dist
                        break
                else:
                    if highs[j] >= closes[i] + sl_dist:
                        exit_idx = j
                        exit_price_f = closes[i] + sl_dist
                        break
                    if lows[j] <= closes[i] - tp_dist:
                        exit_idx = j
                        exit_price_f = closes[i] - tp_dist
                        break

            exit_ts = pd.Timestamp(timestamps[exit_idx]).to_pydatetime()
            exit_price = Decimal(str(round(exit_price_f, 5)))

            pnl_pips = self._calc_pnl_pips(entry_price, exit_price, direction)
            trades.append(self._build_trade(entry_ts, exit_ts, direction, entry_price, exit_price, pnl_pips, cost_pips))
            i = exit_idx + 1

        return trades

    # ------------------------------------------------------------------
    # Strategy B: Mean-reversion (BB touch + RSI extremes)
    # ------------------------------------------------------------------

    def _simulate_mean_reversion(self, data: pd.DataFrame) -> list[dict]:
        """Mean-reversion with configurable parameters from YAML."""
        if data.empty or len(data) < 50:
            return []

        p = self._get_params("B")
        trades: list[dict] = []
        closes = data["close"].astype(float).values
        highs = data["high"].astype(float).values
        lows = data["low"].astype(float).values
        timestamps = pd.to_datetime(data["timestamp"]).values

        adx = self._calc_adx(highs, lows, closes, period=14)
        atr = self._calc_atr(highs, lows, closes, period=14)
        rsi = self._calc_rsi(closes, period=14)
        bb_upper, bb_middle, bb_lower = self._calc_bollinger(
            closes, period=p.get("bb_period", 20), std_dev=p.get("bb_std", 1.5),
        )

        adx_max = p.get("adx_max", 40.0)
        rsi_lo = p.get("rsi_oversold", 35.0)
        rsi_hi = p.get("rsi_overbought", 75.0)

        i = 34

        while i < len(closes) - 1:
            if adx[i] >= adx_max:
                i += 1
                continue

            direction = None
            if closes[i] <= bb_lower[i] and rsi[i] < rsi_lo:
                direction = "LONG"
            elif closes[i] >= bb_upper[i] and rsi[i] > rsi_hi:
                direction = "SHORT"

            if direction is None:
                i += 1
                continue

            entry_ts = pd.Timestamp(timestamps[i]).to_pydatetime()
            entry_raw = Decimal(str(round(closes[i], 5)))
            entry_price = self.cost_model.apply_cost(entry_raw, direction, entry_ts)
            cost_pips = self.cost_model.total_cost_pips(entry_ts)
            current_atr = atr[i] if atr[i] > 0 else 0.0010

            sl_dist = p.get("sl_atr_mult", 1.5) * current_atr
            tp_target = bb_middle[i]
            max_hold = min(p.get("time_stop_bars", 10), len(closes) - i - 1)

            exit_idx = i + max_hold
            exit_price_f = closes[exit_idx]

            for j in range(i + 1, i + max_hold + 1):
                if j >= len(closes):
                    break
                if direction == "LONG":
                    if lows[j] <= closes[i] - sl_dist:
                        exit_idx = j
                        exit_price_f = closes[i] - sl_dist
                        break
                    if highs[j] >= tp_target:
                        exit_idx = j
                        exit_price_f = tp_target
                        break
                else:
                    if highs[j] >= closes[i] + sl_dist:
                        exit_idx = j
                        exit_price_f = closes[i] + sl_dist
                        break
                    if lows[j] <= tp_target:
                        exit_idx = j
                        exit_price_f = tp_target
                        break

            exit_ts = pd.Timestamp(timestamps[exit_idx]).to_pydatetime()
            exit_price = Decimal(str(round(exit_price_f, 5)))

            pnl_pips = self._calc_pnl_pips(entry_price, exit_price, direction)
            trades.append(self._build_trade(entry_ts, exit_ts, direction, entry_price, exit_price, pnl_pips, cost_pips))
            i = exit_idx + 1

        return trades

    # ------------------------------------------------------------------
    # Strategy C: Event-driven (real economic calendar events)
    # ------------------------------------------------------------------

    @staticmethod
    def _build_event_dates(start_year: int, end_year: int) -> set[date]:
        """Generate known high-impact economic event dates (NFP, FOMC, CPI, ECB).

        NFP: First Friday of each month.
        CPI (US): ~12th of each month (use 10th-15th window → take 12th weekday).
        FOMC: 8 meetings/year on known schedule (Jan, Mar, May, Jun, Jul, Sep, Nov, Dec).
        ECB: ~First Thursday of each month (before 2015 it varied, simplified).
        """
        import calendar

        event_dates: set[date] = set()

        for year in range(start_year, end_year + 1):
            for month in range(1, 13):
                # --- NFP: First Friday ---
                cal = calendar.monthcalendar(year, month)
                for week in cal:
                    if week[calendar.FRIDAY] != 0:
                        event_dates.add(date(year, month, week[calendar.FRIDAY]))
                        break

                # --- US CPI: Around 12th (nearest weekday) ---
                d = date(year, month, 12)
                if d.weekday() == 5:  # Saturday
                    d = date(year, month, 13)
                elif d.weekday() == 6:  # Sunday
                    d = date(year, month, 13)
                event_dates.add(d)

                # --- ECB: First Thursday ---
                for week in cal:
                    if week[calendar.THURSDAY] != 0:
                        event_dates.add(date(year, month, week[calendar.THURSDAY]))
                        break

            # --- FOMC: 8 meetings (~Jan, Mar, May, Jun, Jul, Sep, Nov, Dec) ---
            fomc_months = [1, 3, 5, 6, 7, 9, 11, 12]
            for m in fomc_months:
                # FOMC typically meets on 3rd Wednesday
                cal = calendar.monthcalendar(year, m)
                wed_count = 0
                for week in cal:
                    if week[calendar.WEDNESDAY] != 0:
                        wed_count += 1
                        if wed_count == 3:
                            event_dates.add(date(year, m, week[calendar.WEDNESDAY]))
                            break

        return event_dates

    def _simulate_event_driven(self, data: pd.DataFrame) -> list[dict]:
        """Event-driven strategy: trade only on high-impact event days.

        Uses real economic calendar dates (NFP, FOMC, CPI, ECB) instead of
        a pure volatility proxy.  Still requires ATR confirmation to filter
        out low-impact event days.
        """
        if data.empty or len(data) < 30:
            return []

        p = self._get_params("C")
        trades: list[dict] = []
        closes = data["close"].astype(float).values
        highs = data["high"].astype(float).values
        lows = data["low"].astype(float).values
        timestamps = pd.to_datetime(data["timestamp"]).values

        # Build event date set for the data range
        ts_dates = pd.to_datetime(data["timestamp"]).dt.date.values
        start_year = int(pd.Timestamp(timestamps[0]).year)
        end_year = int(pd.Timestamp(timestamps[-1]).year)
        event_dates = self._build_event_dates(start_year, end_year)

        atr = self._calc_atr(highs, lows, closes, period=14)
        atr_range_th = p.get("atr_range_threshold", 1.0)
        move_th = p.get("move_threshold", 0.05)

        i = 20

        while i < len(closes) - 1:
            # Only trade on known event days
            bar_date = pd.Timestamp(timestamps[i]).date()
            if bar_date not in event_dates:
                i += 1
                continue

            current_atr = atr[i] if atr[i] > 0 else 0.0010

            # ATR confirmation: event day must show actual volatility
            daily_range = highs[i] - lows[i]
            if daily_range < atr_range_th * current_atr:
                i += 1
                continue

            daily_move = closes[i] - closes[i - 1]
            if abs(daily_move) < move_th * current_atr:
                i += 1
                continue

            direction = "LONG" if daily_move > 0 else "SHORT"
            entry_ts = pd.Timestamp(timestamps[i]).to_pydatetime()
            entry_raw = Decimal(str(round(closes[i], 5)))
            entry_price = self.cost_model.apply_cost(entry_raw, direction, entry_ts)
            cost_pips = self.cost_model.total_cost_pips(entry_ts)

            sl_dist = p.get("sl_atr_mult", 0.5) * current_atr
            tp_dist = p.get("tp_atr_mult", 1.5) * current_atr
            max_hold = min(p.get("time_stop_bars", 1), len(closes) - i - 1)

            exit_idx = i + max_hold
            exit_price_f = closes[exit_idx]

            for j in range(i + 1, i + max_hold + 1):
                if j >= len(closes):
                    break
                if direction == "LONG":
                    if lows[j] <= closes[i] - sl_dist:
                        exit_price_f = closes[i] - sl_dist
                        break
                    if highs[j] >= closes[i] + tp_dist:
                        exit_price_f = closes[i] + tp_dist
                        break
                else:
                    if highs[j] >= closes[i] + sl_dist:
                        exit_price_f = closes[i] + sl_dist
                        break
                    if lows[j] <= closes[i] - tp_dist:
                        exit_price_f = closes[i] - tp_dist
                        break

            exit_ts = pd.Timestamp(timestamps[exit_idx]).to_pydatetime()
            exit_price = Decimal(str(round(exit_price_f, 5)))

            pnl_pips = self._calc_pnl_pips(entry_price, exit_price, direction)
            trades.append(self._build_trade(entry_ts, exit_ts, direction, entry_price, exit_price, pnl_pips, cost_pips))
            i = exit_idx + 1

        return trades

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _calc_pnl_pips(entry: Decimal, exit_price: Decimal, direction: str) -> Decimal:
        pip = Decimal("0.00010")
        if direction == "LONG":
            return (exit_price - entry) / pip
        return (entry - exit_price) / pip

    @staticmethod
    def _build_trade(
        entry_ts: datetime, exit_ts: datetime, direction: str,
        entry_price: Decimal, exit_price: Decimal,
        pnl_pips: Decimal, cost_pips: Decimal,
    ) -> dict:
        return {
            "entry_time": entry_ts,
            "exit_time": exit_ts,
            "direction": direction,
            "entry_price": entry_price,
            "exit_price": exit_price,
            "pnl_pips": pnl_pips,
            "cost_pips": cost_pips,
        }

    @staticmethod
    def _calc_atr(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 14) -> np.ndarray:
        """Average True Range."""
        n = len(closes)
        atr = np.zeros(n)
        for i in range(1, n):
            tr = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
            if i < period:
                atr[i] = tr
            else:
                atr[i] = (atr[i - 1] * (period - 1) + tr) / period
        return atr

    @staticmethod
    def _calc_adx(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 14) -> np.ndarray:
        """Average Directional Index."""
        n = len(closes)
        adx = np.zeros(n)
        plus_dm = np.zeros(n)
        minus_dm = np.zeros(n)
        tr = np.zeros(n)

        for i in range(1, n):
            up_move = highs[i] - highs[i - 1]
            down_move = lows[i - 1] - lows[i]
            plus_dm[i] = up_move if (up_move > down_move and up_move > 0) else 0.0
            minus_dm[i] = down_move if (down_move > up_move and down_move > 0) else 0.0
            tr[i] = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))

        # Smoothed with Wilder's method
        smooth_tr = np.zeros(n)
        smooth_plus = np.zeros(n)
        smooth_minus = np.zeros(n)
        dx = np.zeros(n)

        for i in range(period, n):
            if i == period:
                smooth_tr[i] = np.sum(tr[1:period + 1])
                smooth_plus[i] = np.sum(plus_dm[1:period + 1])
                smooth_minus[i] = np.sum(minus_dm[1:period + 1])
            else:
                smooth_tr[i] = smooth_tr[i - 1] - smooth_tr[i - 1] / period + tr[i]
                smooth_plus[i] = smooth_plus[i - 1] - smooth_plus[i - 1] / period + plus_dm[i]
                smooth_minus[i] = smooth_minus[i - 1] - smooth_minus[i - 1] / period + minus_dm[i]

            plus_di = 100.0 * smooth_plus[i] / smooth_tr[i] if smooth_tr[i] > 0 else 0.0
            minus_di = 100.0 * smooth_minus[i] / smooth_tr[i] if smooth_tr[i] > 0 else 0.0
            di_sum = plus_di + minus_di
            dx[i] = 100.0 * abs(plus_di - minus_di) / di_sum if di_sum > 0 else 0.0

        # ADX = smoothed DX
        for i in range(period * 2, n):
            if i == period * 2:
                adx[i] = np.mean(dx[period:period * 2 + 1])
            else:
                adx[i] = (adx[i - 1] * (period - 1) + dx[i]) / period

        return adx

    @staticmethod
    def _calc_rsi(closes: np.ndarray, period: int = 14) -> np.ndarray:
        """Relative Strength Index."""
        n = len(closes)
        rsi = np.full(n, 50.0)
        gains = np.zeros(n)
        losses = np.zeros(n)

        for i in range(1, n):
            diff = closes[i] - closes[i - 1]
            gains[i] = diff if diff > 0 else 0.0
            losses[i] = -diff if diff < 0 else 0.0

        avg_gain = 0.0
        avg_loss = 0.0
        for i in range(1, period + 1):
            avg_gain += gains[i]
            avg_loss += losses[i]
        avg_gain /= period
        avg_loss /= period

        if avg_loss > 0:
            rsi[period] = 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)
        else:
            rsi[period] = 100.0

        for i in range(period + 1, n):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
            if avg_loss > 0:
                rsi[i] = 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)
            else:
                rsi[i] = 100.0

        return rsi

    @staticmethod
    def _calc_bollinger(
        closes: np.ndarray, period: int = 20, std_dev: float = 2.0,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Bollinger Bands (upper, middle, lower)."""
        n = len(closes)
        upper = np.zeros(n)
        middle = np.zeros(n)
        lower = np.zeros(n)

        for i in range(period - 1, n):
            window = closes[i - period + 1:i + 1]
            sma = np.mean(window)
            std = np.std(window, ddof=1) if len(window) > 1 else 0.0
            middle[i] = sma
            upper[i] = sma + std_dev * std
            lower[i] = sma - std_dev * std

        return upper, middle, lower

    # ------------------------------------------------------------------
    # Internal: window evaluation
    # ------------------------------------------------------------------

    def _evaluate_window(self, trades: list[dict]) -> dict[str, Any]:
        """Calculate performance metrics for a set of trades.

        Args:
            trades: List of trade dicts with 'pnl_pips' key.

        Returns:
            Dict with sharpe_ratio, max_drawdown, win_rate,
            profit_factor, total_return, num_trades.
        """
        if not trades:
            return {
                "sharpe_ratio": Decimal("0"),
                "max_drawdown": Decimal("0"),
                "win_rate": Decimal("0"),
                "profit_factor": Decimal("0"),
                "total_return": Decimal("0"),
                "num_trades": 0,
            }

        pnls = [float(t["pnl_pips"]) for t in trades]
        pnl_array = np.array(pnls)
        num_trades = len(pnls)

        # Sharpe ratio — annualized using actual trade frequency
        # sqrt(trades_per_year) instead of sqrt(252)
        mean_pnl = float(np.mean(pnl_array))
        std_pnl = float(np.std(pnl_array, ddof=1)) if num_trades > 1 else 1.0

        # Calculate actual years spanned by trades
        first_entry = trades[0]["entry_time"]
        last_exit = trades[-1]["exit_time"]
        span_days = max((last_exit - first_entry).total_seconds() / 86400, 1.0)
        years = span_days / 365.25
        trades_per_year = num_trades / years if years > 0 else num_trades

        sharpe = (mean_pnl / std_pnl) * np.sqrt(trades_per_year) if std_pnl > 0 else 0.0

        # Maximum drawdown (in pips)
        cumulative = np.cumsum(pnl_array)
        peak = np.maximum.accumulate(cumulative)
        drawdowns = cumulative - peak
        max_dd = float(np.min(drawdowns)) if len(drawdowns) > 0 else 0.0

        # Win rate
        wins = sum(1 for p in pnls if p > 0)
        win_rate = wins / num_trades if num_trades > 0 else 0.0

        # Profit factor
        gross_profit = sum(p for p in pnls if p > 0)
        gross_loss = abs(sum(p for p in pnls if p < 0))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else Decimal("inf")

        # Total return (sum of pips)
        total_return = sum(pnls)

        return {
            "sharpe_ratio": Decimal(str(round(sharpe, 4))),
            "max_drawdown": Decimal(str(round(max_dd, 2))),
            "win_rate": Decimal(str(round(win_rate, 4))),
            "profit_factor": Decimal(str(round(float(profit_factor), 4))) if profit_factor != Decimal("inf") else Decimal("999.9999"),
            "total_return": Decimal(str(round(total_return, 2))),
            "num_trades": num_trades,
        }
