import { cn } from "@/lib/utils";
import type { BacktestTrade } from "@/api/types";

interface TradeListProps {
  trades: BacktestTrade[];
  strategyId: string;
}

function formatDt(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function formatDuration(hours: number): string {
  if (hours < 24) return `${hours.toFixed(1)}h`;
  return `${(hours / 24).toFixed(1)}d`;
}

export function TradeList({ trades, strategyId }: TradeListProps) {
  if (trades.length === 0) {
    return <p className="py-2 text-xs text-muted-foreground">No trades</p>;
  }

  return (
    <div className="max-h-48 overflow-auto">
      <table className="w-full text-xs">
        <thead className="sticky top-0 bg-card">
          <tr className="border-b border-border text-left text-muted-foreground">
            <th className="px-2 py-1 font-medium">#</th>
            <th className="px-2 py-1 font-medium">Dir</th>
            <th className="px-2 py-1 font-medium">Entry</th>
            <th className="px-2 py-1 font-medium text-right">Entry Price</th>
            <th className="px-2 py-1 font-medium text-right">Exit Price</th>
            <th className="px-2 py-1 font-medium text-right">PnL (pips)</th>
            <th className="px-2 py-1 font-medium text-right">Duration</th>
          </tr>
        </thead>
        <tbody>
          {trades.map((t, i) => {
            const pnl = parseFloat(t.pnl_pips);
            return (
              <tr
                key={`${strategyId}-${i}`}
                className="border-b border-border/30 hover:bg-muted/20"
              >
                <td className="px-2 py-1 tabular-nums text-muted-foreground">
                  {i + 1}
                </td>
                <td className="px-2 py-1">
                  <span
                    className={cn(
                      "inline-block rounded px-1 py-0.5 text-[10px] font-bold",
                      t.direction === "LONG"
                        ? "bg-success/15 text-success"
                        : "bg-destructive/15 text-destructive",
                    )}
                  >
                    {t.direction}
                  </span>
                </td>
                <td className="px-2 py-1 tabular-nums text-muted-foreground">
                  {formatDt(t.entry_time)}
                </td>
                <td className="px-2 py-1 text-right tabular-nums">
                  {parseFloat(t.entry_price).toFixed(5)}
                </td>
                <td className="px-2 py-1 text-right tabular-nums">
                  {parseFloat(t.exit_price).toFixed(5)}
                </td>
                <td
                  className={cn(
                    "px-2 py-1 text-right tabular-nums font-medium",
                    pnl > 0 ? "text-success" : pnl < 0 ? "text-destructive" : "text-muted-foreground",
                  )}
                >
                  {pnl > 0 ? "+" : ""}{pnl.toFixed(1)}
                </td>
                <td className="px-2 py-1 text-right tabular-nums text-muted-foreground">
                  {formatDuration(t.duration_hours)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
