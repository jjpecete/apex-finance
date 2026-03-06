import { cn } from "@/lib/utils";
import { useDashboardStore, type Timeframe } from "@/stores/dashboard";

const TIMEFRAMES: Timeframe[] = ["H1", "H4", "D"];

export function TimeframeSelector() {
  const selectedTimeframe = useDashboardStore((s) => s.selectedTimeframe);
  const setTimeframe = useDashboardStore((s) => s.setTimeframe);

  return (
    <div className="flex gap-1">
      {TIMEFRAMES.map((tf) => (
        <button
          key={tf}
          type="button"
          onClick={() => setTimeframe(tf)}
          className={cn(
            "rounded px-2.5 py-1 text-xs font-medium transition-colors",
            tf === selectedTimeframe
              ? "bg-primary text-primary-foreground"
              : "bg-muted text-muted-foreground hover:bg-muted/80 hover:text-foreground",
          )}
        >
          {tf}
        </button>
      ))}
    </div>
  );
}
