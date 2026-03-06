import { cn, formatPercent } from "@/lib/utils";

interface PortfolioMetricsProps {
  aggregateRiskPct: string | undefined;
}

export function PortfolioMetrics({ aggregateRiskPct }: PortfolioMetricsProps) {
  const riskValue = aggregateRiskPct != null ? Number(aggregateRiskPct) : NaN;
  const riskLabel = Number.isNaN(riskValue)
    ? "--"
    : formatPercent(aggregateRiskPct);

  const riskColorClass = Number.isNaN(riskValue)
    ? "text-muted-foreground"
    : riskValue > 5
      ? "text-destructive"
      : riskValue > 3
        ? "text-warning"
        : "text-success";

  return (
    <div className="flex items-center gap-2 rounded bg-muted/50 px-3 py-1.5">
      <span className="text-xs text-muted-foreground">Aggregate Risk</span>
      <span className={cn("text-sm font-semibold tabular-nums", riskColorClass)}>
        {riskLabel}
      </span>
    </div>
  );
}
