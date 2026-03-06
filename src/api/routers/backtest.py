"""Backtest execution endpoint."""

from __future__ import annotations

import asyncio
import time

import structlog
from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import get_settings
from src.api.schemas.backtest import (
    BacktestCandle,
    BacktestRequest,
    BacktestResponse,
    BacktestStrategyResult,
    BacktestTradeResponse,
    WFAWindowResponse,
)
from src.config.settings import Settings

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/api/backtest", tags=["backtest"])

_backtest_lock = asyncio.Lock()


@router.post("/run", response_model=BacktestResponse)
async def run_backtest(
    body: BacktestRequest,
    settings: Settings = Depends(get_settings),
) -> BacktestResponse:
    """Trigger a walk-forward analysis for specified strategies."""
    if _backtest_lock.locked():
        raise HTTPException(
            status_code=409,
            detail="A backtest is already in progress",
        )

    async with _backtest_lock:
        start = time.monotonic()
        results: list[BacktestStrategyResult] = []

        strategy_ids = body.strategies or ["A", "B", "C"]

        try:
            from src.backtest.engine import BacktestEngine
            from src.clients.yfinance_client import YFinanceClient

            engine = BacktestEngine()
            yf_client = YFinanceClient()
            df = yf_client.fetch_candles(
                "EUR_USD", body.timeframe, count=50000,
                start="2010-01-01",
            )

            if body.from_date:
                df = df[df["timestamp"] >= body.from_date]
            if body.to_date:
                df = df[df["timestamp"] <= body.to_date]

            for strat_id in strategy_ids:
                wfa = engine.run_full_backtest(strat_id, df)

                windows = [
                    WFAWindowResponse(
                        window_id=w.window_id,
                        train_start=w.is_start.isoformat(),
                        train_end=w.is_end.isoformat(),
                        test_start=w.oos_start.isoformat(),
                        test_end=w.oos_end.isoformat(),
                        sharpe_ratio=str(w.sharpe_ratio),
                        max_drawdown=str(w.max_drawdown),
                        num_trades=w.num_trades,
                    )
                    for w in wfa.windows
                ]

                # Collect all trades with duration
                all_trades = [t for w in wfa.windows for t in w.trades]
                trade_responses: list[BacktestTradeResponse] = []
                total_duration_h = 0.0

                for t in all_trades:
                    entry_t = t["entry_time"]
                    exit_t = t["exit_time"]
                    dur_h = round((exit_t - entry_t).total_seconds() / 3600, 1)
                    total_duration_h += dur_h
                    trade_responses.append(
                        BacktestTradeResponse(
                            entry_time=entry_t.isoformat(),
                            exit_time=exit_t.isoformat(),
                            direction=t["direction"],
                            entry_price=str(t["entry_price"]),
                            exit_price=str(t["exit_price"]),
                            pnl_pips=str(t["pnl_pips"]),
                            duration_hours=dur_h,
                        )
                    )

                avg_dur = round(total_duration_h / len(all_trades), 1) if all_trades else 0.0

                # Build equity curve (cumulative PnL over trades)
                equity_curve: list[dict] = []
                cum_pnl = 0.0
                for tr in trade_responses:
                    cum_pnl += float(tr.pnl_pips)
                    equity_curve.append({
                        "time": tr.exit_time,
                        "pnl": round(cum_pnl, 2),
                    })

                results.append(
                    BacktestStrategyResult(
                        strategy_id=strat_id,
                        total_return=str(wfa.aggregate_total_return),
                        sharpe_ratio=str(wfa.aggregate_sharpe),
                        max_drawdown=str(wfa.aggregate_max_dd),
                        win_rate=str(wfa.aggregate_win_rate),
                        profit_factor=str(wfa.aggregate_profit_factor),
                        num_trades=wfa.total_trades,
                        avg_trade_duration_hours=avg_dur,
                        windows=windows,
                        trades=trade_responses,
                        equity_curve=equity_curve,
                    )
                )

                logger.info(
                    "backtest_strategy_complete",
                    strategy_id=strat_id,
                    sharpe=str(wfa.aggregate_sharpe),
                    num_trades=wfa.total_trades,
                    avg_duration_hours=avg_dur,
                    passed=wfa.passed,
                )

        except ImportError:
            logger.warning("backtest_import_error")
            for strat_id in strategy_ids:
                results.append(BacktestStrategyResult(strategy_id=strat_id))

        except Exception as exc:
            logger.exception("backtest_error")
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        # Build candle data for chart display
        candle_data: list[BacktestCandle] = []
        try:
            import pandas as pd

            for _, row in df.iterrows():
                ts = row["timestamp"]
                ts_str = (
                    ts.isoformat()
                    if isinstance(ts, pd.Timestamp)
                    else str(ts)
                )
                candle_data.append(
                    BacktestCandle(
                        timestamp=ts_str,
                        open=round(float(row["open"]), 5),
                        high=round(float(row["high"]), 5),
                        low=round(float(row["low"]), 5),
                        close=round(float(row["close"]), 5),
                    )
                )
        except Exception:
            logger.warning("backtest_candle_export_failed")

        duration = round(time.monotonic() - start, 2)
        return BacktestResponse(
            status="completed",
            duration_seconds=duration,
            results=results,
            candles=candle_data,
        )
