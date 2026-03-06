import { useCandles } from "@/api/hooks/useCandles";
import { useIndicators } from "@/api/hooks/useIndicators";
import { useSignals } from "@/api/hooks/useSignals";
import { useDashboardStore } from "@/stores/dashboard";
import { PriceChart } from "@/components/chart/PriceChart";
import { TimeframeSelector } from "@/components/chart/TimeframeSelector";
import { IndicatorToggles } from "@/components/chart/IndicatorToggles";

export function ChartPanel() {
  const { data: candles, isLoading: candlesLoading } = useCandles();
  const { data: indicators } = useIndicators();
  const { data: signals } = useSignals();
  const visibleIndicators = useDashboardStore((s) => s.visibleIndicators);

  return (
    <div className="rounded-lg border border-border bg-card">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border px-4 py-3">
        <div className="flex items-center gap-3">
          <h2 className="text-sm font-semibold text-foreground">EUR/USD</h2>
          <TimeframeSelector />
        </div>
        <IndicatorToggles />
      </div>

      {/* Chart body */}
      <div className="relative">
        {candlesLoading && candles.length === 0 ? (
          <div className="flex h-[400px] flex-col gap-3 p-4">
            <div className="h-4 w-24 animate-pulse rounded bg-muted" />
            <div className="flex-1 animate-pulse rounded bg-muted" />
            <div className="flex gap-2">
              <div className="h-3 w-16 animate-pulse rounded bg-muted" />
              <div className="h-3 w-16 animate-pulse rounded bg-muted" />
              <div className="h-3 w-16 animate-pulse rounded bg-muted" />
            </div>
          </div>
        ) : candles.length === 0 ? (
          <div className="flex h-[400px] items-center justify-center text-sm text-muted-foreground">
            No candle data available
          </div>
        ) : (
          <PriceChart
            candles={candles}
            indicators={indicators}
            visibleIndicators={visibleIndicators}
            signals={signals}
          />
        )}
      </div>
    </div>
  );
}
