import { useState, useMemo } from "react";
import { BarChart3, Loader2, Play, XCircle, ChevronDown, ChevronUp } from "lucide-react";
import { useBacktest } from "@/api/hooks/useBacktest";
import { BacktestMetrics } from "@/components/backtest/BacktestMetrics";
import { BacktestChart } from "@/components/backtest/BacktestChart";
import { EquityCurve } from "@/components/backtest/EquityCurve";
import { TradeList } from "@/components/backtest/TradeList";
import { cn } from "@/lib/utils";

const STRATEGY_OPTIONS = [
  { value: "ALL", label: "All Strategies" },
  { value: "A", label: "Strategy A (Trend)" },
  { value: "B", label: "Strategy B (Mean-Rev)" },
  { value: "C", label: "Strategy C (Event)" },
] as const;

export function BacktestPanel() {
  const [selectedStrategy, setSelectedStrategy] = useState("ALL");
  const [showTrades, setShowTrades] = useState(false);
  const { trigger, data, isRunning, error } = useBacktest();

  const curves = useMemo(
    () => (data?.results ?? []).map((r) => ({
      strategyId: r.strategy_id,
      points: r.equity_curve ?? [],
    })),
    [data?.results],
  );

  const chartStrategies = useMemo(
    () => (data?.results ?? []).map((r) => ({
      id: r.strategy_id,
      trades: r.trades ?? [],
    })),
    [data?.results],
  );

  return (
    <div className="flex flex-col rounded-lg border border-border bg-card p-4">
      {/* Header */}
      <div className="mb-3 flex items-center gap-2">
        <BarChart3 className="h-4 w-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">
          Walk-Forward Backtest
        </h2>
      </div>

      {/* Controls */}
      <div className="mb-3 flex items-center gap-2">
        <select
          value={selectedStrategy}
          onChange={(e) => setSelectedStrategy(e.target.value)}
          disabled={isRunning}
          className={cn(
            "rounded-md border border-border bg-background px-2 py-1.5 text-sm text-foreground",
            "focus:outline-none focus:ring-1 focus:ring-primary",
            "disabled:pointer-events-none disabled:opacity-50",
          )}
        >
          {STRATEGY_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>

        <button
          type="button"
          disabled={isRunning}
          onClick={() => trigger(selectedStrategy)}
          className={cn(
            "inline-flex items-center justify-center gap-2 rounded-md px-4 py-1.5 text-sm font-medium transition-colors",
            "border border-primary bg-primary text-primary-foreground",
            "hover:bg-primary/90",
            "disabled:pointer-events-none disabled:opacity-50",
          )}
        >
          {isRunning ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Running...
            </>
          ) : (
            <>
              <Play className="h-4 w-4" />
              Run Backtest
            </>
          )}
        </button>

        {data != null && !isRunning && (
          <span className="ml-auto text-xs text-muted-foreground">
            Completed in {data.duration_seconds.toFixed(2)}s
          </span>
        )}
      </div>

      {/* Error */}
      {error != null && (
        <div className="mb-3 flex items-center gap-1.5 rounded-md border border-destructive/30 bg-destructive/10 px-2 py-1.5">
          <XCircle className="h-3.5 w-3.5 text-destructive" />
          <span className="text-xs text-destructive">{error.message}</span>
        </div>
      )}

      {/* Loading */}
      {isRunning && (
        <p className="text-sm text-muted-foreground">
          Running walk-forward analysis... this may take a moment.
        </p>
      )}

      {/* Results */}
      {data != null && !isRunning && (
        <>
          <BacktestMetrics results={data.results} />

          {/* Candlestick Chart with Trade Markers */}
          {(data.candles?.length ?? 0) > 0 && (
            <div className="mt-4">
              <h3 className="mb-2 text-xs font-semibold text-muted-foreground uppercase tracking-wide">
                Price Chart with Trades
              </h3>
              <BacktestChart
                candles={data.candles}
                strategies={chartStrategies}
              />
            </div>
          )}

          {/* Equity Curve */}
          <div className="mt-4">
            <h3 className="mb-2 text-xs font-semibold text-muted-foreground uppercase tracking-wide">
              Equity Curve (Cumulative PnL in pips)
            </h3>
            <EquityCurve curves={curves} />
          </div>

          {/* Trade List Toggle */}
          <button
            type="button"
            onClick={() => setShowTrades(!showTrades)}
            className="mt-3 flex items-center gap-1 text-xs font-medium text-primary hover:text-primary/80 transition-colors"
          >
            {showTrades ? (
              <ChevronUp className="h-3.5 w-3.5" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5" />
            )}
            {showTrades ? "Hide" : "Show"} Trade Details ({data.results.reduce((sum, r) => sum + r.num_trades, 0)} trades)
          </button>

          {showTrades && (
            <div className="mt-2 space-y-3">
              {data.results.map((r) => (
                <div key={r.strategy_id}>
                  <h4 className="mb-1 text-xs font-semibold text-foreground">
                    Strategy {r.strategy_id}{" "}
                    <span className="font-normal text-muted-foreground">
                      ({r.num_trades} trades, avg {r.avg_trade_duration_hours < 24
                        ? `${r.avg_trade_duration_hours.toFixed(1)}h`
                        : `${(r.avg_trade_duration_hours / 24).toFixed(1)}d`})
                    </span>
                  </h4>
                  <TradeList trades={r.trades ?? []} strategyId={r.strategy_id} />
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {/* Empty state */}
      {data == null && !isRunning && error == null && (
        <p className="text-sm text-muted-foreground">
          Select a strategy and click Run Backtest to start walk-forward analysis.
        </p>
      )}
    </div>
  );
}
