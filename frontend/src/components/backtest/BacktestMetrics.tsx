import { cn } from "@/lib/utils";
import type { BacktestStrategyResult } from "@/api/types";

interface BacktestMetricsProps {
  results: BacktestStrategyResult[];
}

function metricValue(raw: string | null): number | null {
  if (raw == null || raw === "") return null;
  const n = Number(raw);
  return Number.isNaN(n) ? null : n;
}

function formatMetric(raw: string | null, decimals = 2): string {
  const n = metricValue(raw);
  if (n == null) return "--";
  return n.toFixed(decimals);
}

/** Calculate years spanned from trades array. */
function calcYearsFromTrades(trades: { entry_time: string; exit_time: string }[]): number {
  if (trades.length === 0) return 1;
  const first = trades[0];
  const last = trades[trades.length - 1];
  if (!first || !last) return 1;
  const start = new Date(first.entry_time).getTime();
  const end = new Date(last.exit_time).getTime();
  const years = (end - start) / (1000 * 60 * 60 * 24 * 365.25);
  return Math.max(years, 1);
}

// --- Color functions (graduated, contextual) ---

/** Total return in pips — graduated thresholds */
function returnColor(pips: number | null): string {
  if (pips == null) return "text-muted-foreground";
  if (pips >= 5000) return "text-success";        // Excellent
  if (pips >= 1000) return "text-emerald-400";     // Good
  if (pips >= 0) return "text-warning";            // Mediocre positive
  return "text-destructive";                        // Loss
}

/** Annual return in pips */
function annualReturnColor(pips: number | null): string {
  if (pips == null) return "text-muted-foreground";
  if (pips >= 500) return "text-success";
  if (pips >= 200) return "text-emerald-400";
  if (pips >= 0) return "text-warning";
  return "text-destructive";
}

function sharpeColor(raw: string | null): string {
  const n = metricValue(raw);
  if (n == null) return "text-muted-foreground";
  if (n >= 1.0) return "text-success";
  if (n >= 0.5) return "text-emerald-400";
  if (n >= 0) return "text-warning";
  return "text-destructive";
}

function drawdownColor(raw: string | null): string {
  const n = metricValue(raw);
  if (n == null) return "text-muted-foreground";
  if (n < -500) return "text-destructive";
  if (n < -200) return "text-orange-400";
  if (n < 0) return "text-warning";
  return "text-muted-foreground";
}

function winRateColor(raw: string | null): string {
  const n = metricValue(raw);
  if (n == null) return "text-muted-foreground";
  if (n >= 0.55) return "text-success";
  if (n >= 0.45) return "text-warning";
  return "text-destructive";
}

function profitFactorColor(raw: string | null): string {
  const n = metricValue(raw);
  if (n == null) return "text-muted-foreground";
  if (n >= 1.5) return "text-success";
  if (n >= 1.0) return "text-warning";
  return "text-destructive";
}

export function BacktestMetrics({ results }: BacktestMetricsProps) {
  if (results.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">No results available</p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-xs text-muted-foreground">
            <th className="pb-2 pr-3 font-medium">Strategy</th>
            <th className="pb-2 pr-3 font-medium text-right">Total (pips)</th>
            <th className="pb-2 pr-3 font-medium text-right">Annual (pips/yr)</th>
            <th className="pb-2 pr-3 font-medium text-right">Sharpe</th>
            <th className="pb-2 pr-3 font-medium text-right">Max DD</th>
            <th className="pb-2 pr-3 font-medium text-right">Win Rate</th>
            <th className="pb-2 pr-3 font-medium text-right">PF</th>
            <th className="pb-2 pr-3 font-medium text-right"># Trades</th>
            <th className="pb-2 font-medium text-right">Avg Duration</th>
          </tr>
        </thead>
        <tbody>
          {results.map((r) => {
            const totalReturn = metricValue(r.total_return);
            const years = calcYearsFromTrades(r.trades);
            const annualReturn = totalReturn != null ? totalReturn / years : null;

            return (
              <tr
                key={r.strategy_id}
                className="border-b border-border/50 last:border-b-0"
              >
                <td className="py-2 pr-3 font-medium text-foreground">
                  {r.strategy_id}
                </td>
                <td
                  className={cn(
                    "py-2 pr-3 text-right tabular-nums",
                    returnColor(totalReturn),
                  )}
                >
                  {totalReturn != null ? totalReturn.toFixed(0) : "--"}
                </td>
                <td
                  className={cn(
                    "py-2 pr-3 text-right tabular-nums",
                    annualReturnColor(annualReturn),
                  )}
                >
                  {annualReturn != null ? annualReturn.toFixed(0) : "--"}
                </td>
                <td
                  className={cn(
                    "py-2 pr-3 text-right tabular-nums",
                    sharpeColor(r.sharpe_ratio),
                  )}
                >
                  {formatMetric(r.sharpe_ratio, 2)}
                </td>
                <td
                  className={cn(
                    "py-2 pr-3 text-right tabular-nums",
                    drawdownColor(r.max_drawdown),
                  )}
                >
                  {formatMetric(r.max_drawdown, 0)}
                </td>
                <td
                  className={cn(
                    "py-2 pr-3 text-right tabular-nums",
                    winRateColor(r.win_rate),
                  )}
                >
                  {formatWinRate(r.win_rate)}
                </td>
                <td
                  className={cn(
                    "py-2 pr-3 text-right tabular-nums",
                    profitFactorColor(r.profit_factor),
                  )}
                >
                  {formatMetric(r.profit_factor, 2)}
                </td>
                <td className="py-2 pr-3 text-right tabular-nums text-foreground">
                  {r.num_trades}
                </td>
                <td className="py-2 text-right tabular-nums text-muted-foreground">
                  {formatDuration(r.avg_trade_duration_hours)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function formatWinRate(raw: string | null): string {
  const n = metricValue(raw);
  if (n == null) return "--";
  return `${(n * 100).toFixed(1)}%`;
}

function formatDuration(hours: number): string {
  if (hours <= 0) return "--";
  if (hours < 24) return `${hours.toFixed(1)}h`;
  const days = hours / 24;
  return `${days.toFixed(1)}d`;
}
