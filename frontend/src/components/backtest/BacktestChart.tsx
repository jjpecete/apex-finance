import { useEffect, useRef, useState } from "react";
import {
  createChart,
  createSeriesMarkers,
  CandlestickSeries,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
  type Time,
} from "lightweight-charts";
import type {
  BacktestCandleData,
  BacktestTrade,
} from "@/api/types";
import { cn } from "@/lib/utils";

const BG = "#09090b";
const TEXT = "#a1a1aa";
const GRID = "#1a1a1e";
const BORDER = "#27272a";

const DEFAULT_COLORS = { entry: "#f59e0b", exit: "#fbbf24", line: "#f59e0b80" };

const STRATEGY_COLORS: Record<string, { entry: string; exit: string; line: string }> = {
  A: { entry: "#f59e0b", exit: "#fbbf24", line: "#f59e0b80" },
  B: { entry: "#8b5cf6", exit: "#a78bfa", line: "#8b5cf680" },
  C: { entry: "#06b6d4", exit: "#22d3ee", line: "#06b6d480" },
};

const RANGE_OPTIONS = [
  { label: "6M", bars: 130 },
  { label: "1Y", bars: 252 },
  { label: "2Y", bars: 504 },
  { label: "5Y", bars: 1260 },
  { label: "All", bars: 0 },
] as const;

interface BacktestChartProps {
  candles: BacktestCandleData[];
  strategies: { id: string; trades: BacktestTrade[] }[];
}

function toTime(iso: string): Time {
  const d = new Date(iso);
  return (Math.floor(d.getTime() / 1000) - d.getTimezoneOffset() * 60) as unknown as Time;
}

export function BacktestChart({ candles, strategies }: BacktestChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const [activeStrategies, setActiveStrategies] = useState<Set<string>>(
    () => new Set(strategies.map((s) => s.id)),
  );
  const [visibleRange, setVisibleRange] = useState("1Y");

  // Create chart
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const chart = createChart(el, {
      layout: { background: { color: BG }, textColor: TEXT },
      grid: { vertLines: { color: GRID }, horzLines: { color: GRID } },
      rightPriceScale: {
        borderColor: BORDER,
        mode: 0,
      },
      timeScale: {
        borderColor: BORDER,
        timeVisible: true,
        secondsVisible: false,
        minBarSpacing: 3,
      },
      crosshair: {
        horzLine: { color: "#52525b" },
        vertLine: { color: "#52525b" },
      },
      width: el.clientWidth,
      height: el.clientHeight,
    });
    chartRef.current = chart;

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (entry) chart.resize(entry.contentRect.width, entry.contentRect.height);
    });
    observer.observe(el);

    return () => {
      observer.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, []);

  // Store processed candle data for range effect
  const candleDataRef = useRef<{ time: Time; open: number; high: number; low: number; close: number }[]>([]);

  // Set candle data + trade markers (only when data or strategy toggles change)
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart || candles.length === 0) return;

    // Candlestick series
    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: "#22c55e",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#22c55e",
      wickDownColor: "#ef4444",
      priceFormat: { type: "price", precision: 5, minMove: 0.00001 },
    });

    const candleData = candles.map((c) => ({
      time: toTime(c.timestamp),
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));
    candleSeries.setData(candleData);
    candleDataRef.current = candleData;

    // Trade markers and lines per strategy
    const extraSeries: ISeriesApi<"Line">[] = [];
    const markerPlugins: { detach: () => void }[] = [];

    for (const strat of strategies) {
      if (!activeStrategies.has(strat.id) || strat.trades.length === 0) continue;
      const colors = STRATEGY_COLORS[strat.id] ?? DEFAULT_COLORS;

      const markers = strat.trades.flatMap((t) => {
        const pnl = parseFloat(t.pnl_pips);
        const isLong = t.direction === "LONG";

        return [
          {
            time: toTime(t.entry_time),
            position: "belowBar" as const,
            color: colors.entry,
            shape: isLong ? ("arrowUp" as const) : ("arrowDown" as const),
            text: `${strat.id} ${t.direction}`,
          },
          {
            time: toTime(t.exit_time),
            position: "aboveBar" as const,
            color: pnl > 0 ? "#22c55e" : "#ef4444",
            shape: "circle" as const,
            text: `${pnl > 0 ? "+" : ""}${pnl.toFixed(0)}`,
          },
        ];
      });

      markers.sort((a, b) => (a.time as number) - (b.time as number));
      const mp = createSeriesMarkers(candleSeries, markers);
      markerPlugins.push(mp);

      // Connector lines
      const lineSeries = chart.addSeries(LineSeries, {
        color: colors.line,
        lineWidth: 1,
        lineStyle: 2,
        priceLineVisible: false,
        lastValueVisible: false,
        crosshairMarkerVisible: false,
      });

      const lineData: { time: Time; value: number }[] = [];
      for (const t of strat.trades) {
        lineData.push({ time: toTime(t.entry_time), value: parseFloat(t.entry_price) });
        lineData.push({ time: toTime(t.exit_time), value: parseFloat(t.exit_price) });
      }
      lineData.sort((a, b) => (a.time as number) - (b.time as number));
      if (lineData.length > 0) {
        lineSeries.setData(lineData);
        extraSeries.push(lineSeries);
      }
    }

    // Set initial visible range (1Y default)
    if (candleData.length > 252) {
      const fromCandle = candleData[candleData.length - 252];
      const toCandle = candleData[candleData.length - 1];
      if (fromCandle && toCandle) {
        chart.timeScale().setVisibleRange({ from: fromCandle.time, to: toCandle.time });
      }
    } else {
      chart.timeScale().fitContent();
    }

    return () => {
      for (const mp of markerPlugins) mp.detach();
      for (const s of extraSeries) chart.removeSeries(s);
      chart.removeSeries(candleSeries);
    };
  }, [candles, strategies, activeStrategies]);

  // Separate effect for range button clicks (doesn't rebuild series)
  useEffect(() => {
    const chart = chartRef.current;
    const candleData = candleDataRef.current;
    if (!chart || candleData.length === 0) return;

    const opt = RANGE_OPTIONS.find((r) => r.label === visibleRange);
    const barsToShow = opt?.bars ?? 0;
    if (barsToShow > 0 && candleData.length > barsToShow) {
      const fromCandle = candleData[candleData.length - barsToShow];
      const toCandle = candleData[candleData.length - 1];
      if (fromCandle && toCandle) {
        chart.timeScale().setVisibleRange({ from: fromCandle.time, to: toCandle.time });
      }
    } else {
      chart.timeScale().fitContent();
    }
  }, [visibleRange]);

  function toggleStrategy(id: string) {
    setActiveStrategies((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  if (candles.length === 0) {
    return (
      <div className="flex h-[400px] items-center justify-center text-sm text-muted-foreground">
        Run a backtest to see the price chart with trades
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2">
      {/* Controls row */}
      <div className="flex items-center justify-between">
        {/* Strategy toggles */}
        <div className="flex items-center gap-3">
          <span className="text-xs text-muted-foreground">Trades:</span>
          {strategies.map((s) => {
            const colors = STRATEGY_COLORS[s.id] ?? DEFAULT_COLORS;
            const active = activeStrategies.has(s.id);
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => toggleStrategy(s.id)}
                className={cn(
                  "flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-medium transition-colors",
                  active
                    ? "bg-muted text-foreground"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                <span
                  className="inline-block h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: active ? colors.entry : "#52525b" }}
                />
                {s.id} ({s.trades.length})
              </button>
            );
          })}
        </div>

        {/* Range buttons */}
        <div className="flex items-center gap-1">
          {RANGE_OPTIONS.map((opt) => (
            <button
              key={opt.label}
              type="button"
              onClick={() => setVisibleRange(opt.label)}
              className={cn(
                "rounded px-2 py-0.5 text-[10px] font-medium transition-colors",
                visibleRange === opt.label
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground",
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Chart */}
      <div ref={containerRef} className="h-[500px] w-full rounded-md border border-border" />

      <p className="text-[10px] text-muted-foreground">
        Scroll to zoom, drag to pan. Arrows = entries, circles = exits (green = profit, red = loss).
      </p>
    </div>
  );
}
