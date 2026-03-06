import { cn } from "@/lib/utils";
import { useDashboardStore } from "@/stores/dashboard";

interface IndicatorDef {
  key: string;
  label: string;
}

const INDICATORS: IndicatorDef[] = [
  { key: "bb", label: "BB" },
  { key: "ema50", label: "EMA50" },
  { key: "ema200", label: "EMA200" },
  { key: "rsi", label: "RSI" },
  { key: "macd", label: "MACD" },
  { key: "stoch", label: "Stoch" },
  { key: "adx", label: "ADX" },
];

export function IndicatorToggles() {
  const visibleIndicators = useDashboardStore((s) => s.visibleIndicators);
  const toggleIndicator = useDashboardStore((s) => s.toggleIndicator);

  return (
    <div className="flex flex-wrap gap-1">
      {INDICATORS.map((ind) => {
        const active = visibleIndicators.has(ind.key);
        return (
          <button
            key={ind.key}
            type="button"
            onClick={() => toggleIndicator(ind.key)}
            className={cn(
              "rounded-full px-2 py-0.5 text-[10px] font-medium transition-colors",
              active
                ? "bg-primary/20 text-primary ring-1 ring-primary/40"
                : "bg-muted text-muted-foreground hover:bg-muted/80 hover:text-foreground",
            )}
          >
            {ind.label}
          </button>
        );
      })}
    </div>
  );
}
