import { Crosshair } from "lucide-react";
import { useStrategies } from "@/api/hooks/useStrategies";
import { cn } from "@/lib/utils";

function regimeFilterBadge(regime: string): string {
  switch (regime.toLowerCase()) {
    case "trending":
      return "bg-trending/15 text-trending border-trending/30";
    case "ranging":
      return "bg-ranging/15 text-ranging border-ranging/30";
    case "volatile":
      return "bg-volatile/15 text-volatile border-volatile/30";
    default:
      return "bg-muted text-muted-foreground border-border";
  }
}

export function StrategyList() {
  const { data: strategies, isLoading } = useStrategies();

  return (
    <div className="flex flex-col rounded-lg border border-border bg-card p-4">
      <div className="mb-3 flex items-center gap-2">
        <Crosshair className="h-4 w-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">Strategies</h2>
      </div>

      {isLoading && (
        <p className="text-sm text-muted-foreground">Loading...</p>
      )}

      {!isLoading && strategies.length === 0 && (
        <p className="text-sm text-muted-foreground">No strategies configured</p>
      )}

      {!isLoading && strategies.length > 0 && (
        <div className="flex flex-col gap-2">
          {strategies.map((strategy) => (
            <div
              key={strategy.id}
              className="flex items-center justify-between rounded-md border border-border bg-card/50 p-2.5"
            >
              <div className="flex flex-col gap-1">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium text-foreground">
                    {strategy.name}
                  </span>
                  <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                    {strategy.type}
                  </span>
                </div>

                {/* Regime filter badges */}
                {strategy.regime_filter.length > 0 && (
                  <div className="flex flex-wrap gap-1 pl-4">
                    {strategy.regime_filter.map((regime) => (
                      <span
                        key={regime}
                        className={cn(
                          "inline-flex items-center rounded-full border px-1.5 py-0.5 text-[10px] font-medium capitalize",
                          regimeFilterBadge(regime),
                        )}
                      >
                        {regime}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              {/* Min R:R */}
              <div className="flex flex-col items-end">
                <span className="text-xs text-muted-foreground">Min R:R</span>
                <span className="text-xs font-medium tabular-nums text-foreground">
                  {typeof strategy.parameters.min_rr === "number"
                    ? strategy.parameters.min_rr.toFixed(1)
                    : "—"}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
