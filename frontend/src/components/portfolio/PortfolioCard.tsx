import { Wallet } from "lucide-react";
import type { PortfolioSnapshot } from "@/api/types";
import { cn, formatCurrency, formatPercent } from "@/lib/utils";
import { PortfolioMetrics } from "@/components/portfolio/PortfolioMetrics";

const DASH = "\u2014";

interface PortfolioCardProps {
  data: PortfolioSnapshot | undefined;
  isLoading: boolean;
}

interface MetricRowProps {
  label: string;
  value: string;
  className?: string;
}

function MetricRow({ label, value, className }: MetricRowProps) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className={cn("text-sm font-medium tabular-nums", className)}>
        {value}
      </span>
    </div>
  );
}

function plColor(value: string | undefined): string {
  if (value == null) return "text-muted-foreground";
  const num = Number(value);
  if (Number.isNaN(num)) return "text-muted-foreground";
  if (num > 0) return "text-long";
  if (num < 0) return "text-short";
  return "text-foreground";
}

function SkeletonRow() {
  return (
    <div className="flex items-center justify-between">
      <div className="h-3 w-20 animate-pulse rounded bg-muted" />
      <div className="h-4 w-16 animate-pulse rounded bg-muted" />
    </div>
  );
}

export function PortfolioCard({ data, isLoading }: PortfolioCardProps) {
  const loading = isLoading || data == null;

  return (
    <div className="flex h-full flex-col rounded-lg border border-border bg-card p-4">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Wallet className="h-4 w-4 text-primary" />
          <h2 className="text-sm font-semibold text-foreground">Portfolio</h2>
        </div>
        {!loading && (
          <PortfolioMetrics aggregateRiskPct={data.aggregate_risk_pct} />
        )}
      </div>

      {loading ? (
        <div className="flex flex-1 flex-col gap-3">
          <SkeletonRow />
          <SkeletonRow />
          <SkeletonRow />
          <SkeletonRow />
          <SkeletonRow />
          <SkeletonRow />
          <SkeletonRow />
        </div>
      ) : (
        <div className="flex flex-1 flex-col gap-2">
          <MetricRow
            label="Balance"
            value={formatCurrency(data.balance)}
          />
          <MetricRow
            label="NAV"
            value={formatCurrency(data.nav)}
          />
          <MetricRow
            label="Unrealized P&L"
            value={formatCurrency(data.unrealized_pl)}
            className={plColor(data.unrealized_pl)}
          />
          <MetricRow
            label="Drawdown"
            value={formatPercent(data.drawdown_pct)}
            className="text-destructive"
          />
          <MetricRow
            label="Max Drawdown"
            value={formatPercent(data.max_drawdown_pct)}
            className="text-destructive"
          />
          <MetricRow
            label="Open Trades"
            value={String(data.open_trade_count)}
          />
          <MetricRow
            label="CPPI Multiplier"
            value={
              data.cppi_multiplier != null
                ? Number(data.cppi_multiplier).toFixed(2)
                : DASH
            }
          />
        </div>
      )}
    </div>
  );
}
