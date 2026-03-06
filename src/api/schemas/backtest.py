"""Backtest request/response schemas."""

from __future__ import annotations

from pydantic import BaseModel, model_validator


class BacktestRequest(BaseModel):
    """Request body for POST /api/backtest/run.

    Accepts either ``strategy_id`` (single strategy) or ``strategies``
    (list).  When neither is provided, all strategies (A, B, C) run.
    """

    strategy_id: str | None = None
    strategies: list[str] | None = None
    timeframe: str = "1d"
    from_date: str | None = None
    to_date: str | None = None

    @model_validator(mode="after")
    def _resolve_strategies(self) -> BacktestRequest:
        """Normalise into a ``strategies`` list."""
        if self.strategies is None:
            if self.strategy_id is not None:
                self.strategies = [self.strategy_id]
            else:
                self.strategies = ["A", "B", "C"]
        return self


class WFAWindowResponse(BaseModel):
    """Single walk-forward analysis window."""

    window_id: int
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    sharpe_ratio: str | None = None
    max_drawdown: str | None = None
    num_trades: int = 0


class BacktestTradeResponse(BaseModel):
    """Single trade from backtest simulation."""

    entry_time: str
    exit_time: str
    direction: str
    entry_price: str
    exit_price: str
    pnl_pips: str
    duration_hours: float


class BacktestStrategyResult(BaseModel):
    """Results for one strategy."""

    strategy_id: str
    total_return: str | None = None
    sharpe_ratio: str | None = None
    max_drawdown: str | None = None
    win_rate: str | None = None
    profit_factor: str | None = None
    num_trades: int = 0
    avg_trade_duration_hours: float = 0.0
    windows: list[WFAWindowResponse] = []
    trades: list[BacktestTradeResponse] = []
    equity_curve: list[dict] = []


class BacktestCandle(BaseModel):
    """OHLC candle for chart display."""

    timestamp: str
    open: float
    high: float
    low: float
    close: float


class BacktestResponse(BaseModel):
    """Response from POST /api/backtest/run."""

    status: str = "completed"
    duration_seconds: float = 0.0
    results: list[BacktestStrategyResult] = []
    candles: list[BacktestCandle] = []
