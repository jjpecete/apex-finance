import type { COTReport } from "@/api/types";
import { cn } from "@/lib/utils";

const DASH = "\u2014";

interface COTGaugeProps {
  report: COTReport | undefined;
}

export function COTGauge({ report }: COTGaugeProps) {
  if (report == null) {
    return (
      <div className="flex flex-col rounded-lg border border-border bg-card p-4">
        <span className="text-xs text-muted-foreground">COT Report</span>
        <span className="mt-2 text-sm text-muted-foreground">{DASH}</span>
      </div>
    );
  }

  const pct = Number(report.net_spec_pct_52w);
  const hasPct = !Number.isNaN(pct);
  const isExtreme = hasPct && (pct > 90 || pct < 10);
  const barWidth = hasPct ? Math.min(Math.max(pct, 0), 100) : 0;
  const barColor = isExtreme ? "bg-warning" : "bg-primary";

  return (
    <div className="flex flex-col rounded-lg border border-border bg-card p-4">
      <span className="text-xs font-semibold text-foreground">
        {report.instrument}
      </span>

      <div className="mt-3 flex flex-col gap-2">
        {/* Net speculative position */}
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Net Speculative</span>
          <span className="text-sm font-medium tabular-nums text-foreground">
            {report.net_speculative != null
              ? new Intl.NumberFormat("en-US").format(report.net_speculative)
              : DASH}
          </span>
        </div>

        {/* 52w percentile bar */}
        <div className="flex flex-col gap-1">
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted-foreground">52w Percentile</span>
            <span
              className={cn(
                "text-xs font-medium tabular-nums",
                isExtreme ? "text-warning" : "text-foreground",
              )}
            >
              {hasPct ? `${pct.toFixed(1)}%` : DASH}
            </span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
            <div
              className={cn(
                "h-full rounded-full transition-all duration-300",
                barColor,
              )}
              style={{ width: `${barWidth}%` }}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
