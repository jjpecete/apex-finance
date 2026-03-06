import { BarChart3, CheckCircle, XCircle } from "lucide-react";
import { cn, formatDecimal, formatPercent } from "@/lib/utils";
import { useRegime } from "@/api/hooks/useRegime";
import { RegimeBadge } from "@/components/regime/RegimeBadge";

const DASH = "\u2014";

export function RegimeIndicator() {
  const { data, isLoading } = useRegime();
  const loading = isLoading || data == null;
  const confidenceNum = loading ? 0 : Number(data.confidence);
  const confidenceWidth = Number.isNaN(confidenceNum)
    ? 0
    : Math.min(Math.max(confidenceNum, 0), 100);

  return (
    <div className="flex h-full flex-col rounded-lg border border-border bg-card p-4">
      <div className="mb-3 flex items-center gap-2">
        <BarChart3 className="h-4 w-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">
          Market Regime
        </h2>
      </div>

      <div className="flex flex-1 flex-col gap-3">
        {/* Regime badge */}
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Regime</span>
          {loading ? (
            <span className="text-sm text-muted-foreground">{DASH}</span>
          ) : (
            <RegimeBadge regime={data.regime} />
          )}
        </div>

        {/* Confidence bar */}
        <div className="flex flex-col gap-1">
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted-foreground">Confidence</span>
            <span className="text-xs font-medium tabular-nums text-foreground">
              {loading ? DASH : formatPercent(data.confidence)}
            </span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
            <div
              className={cn(
                "h-full rounded-full transition-all duration-500",
                loading
                  ? "bg-muted-foreground"
                  : confidenceWidth >= 70
                    ? "bg-success"
                    : confidenceWidth >= 40
                      ? "bg-warning"
                      : "bg-destructive",
              )}
              style={{ width: `${confidenceWidth}%` }}
            />
          </div>
        </div>

        {/* ADX value */}
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">ADX</span>
          <span className="text-sm font-medium tabular-nums text-foreground">
            {loading ? DASH : formatDecimal(data.adx_value)}
          </span>
        </div>

        {/* Detector agreement */}
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">
            Detectors Agree
          </span>
          {loading ? (
            <span className="text-sm text-muted-foreground">{DASH}</span>
          ) : data.detectors_agree ? (
            <CheckCircle className="h-4 w-4 text-success" />
          ) : (
            <XCircle className="h-4 w-4 text-destructive" />
          )}
        </div>

        {/* Pair */}
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Pair</span>
          <span className="text-xs font-medium text-foreground">
            {loading ? DASH : data.pair}
          </span>
        </div>
      </div>
    </div>
  );
}
