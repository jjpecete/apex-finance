import { useEffect, useRef } from "react";
import {
  createChart,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
  type Time,
} from "lightweight-charts";
import type { BacktestEquityPoint } from "@/api/types";

const BG = "#09090b";
const TEXT = "#a1a1aa";
const GRID = "#1a1a1e";
const BORDER = "#27272a";

const STRATEGY_COLORS: Record<string, string> = {
  A: "#f59e0b",
  B: "#8b5cf6",
  C: "#06b6d4",
};

interface EquityCurveProps {
  curves: { strategyId: string; points: BacktestEquityPoint[] }[];
}

function toTime(iso: string): Time {
  const d = new Date(iso);
  return (Math.floor(d.getTime() / 1000) - d.getTimezoneOffset() * 60) as unknown as Time;
}

export function EquityCurve({ curves }: EquityCurveProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);

  // Create chart once
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const chart = createChart(el, {
      layout: { background: { color: BG }, textColor: TEXT },
      grid: { vertLines: { color: GRID }, horzLines: { color: GRID } },
      rightPriceScale: { borderColor: BORDER },
      timeScale: { borderColor: BORDER, timeVisible: true, secondsVisible: false },
      crosshair: { horzLine: { color: "#52525b" }, vertLine: { color: "#52525b" } },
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

  // Set data
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;

    const seriesList: ISeriesApi<"Line">[] = [];

    for (const curve of curves) {
      if (curve.points.length === 0) continue;
      const color = STRATEGY_COLORS[curve.strategyId] ?? "#ffffff";
      const s = chart.addSeries(LineSeries, {
        color,
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: true,
        title: curve.strategyId,
        priceFormat: { type: "price", precision: 0, minMove: 1 },
      });

      const data = curve.points.map((p) => ({
        time: toTime(p.time),
        value: p.pnl,
      }));
      s.setData(data);
      seriesList.push(s);
    }

    chart.timeScale().fitContent();

    return () => {
      for (const s of seriesList) chart.removeSeries(s);
    };
  }, [curves]);

  const hasData = curves.some((c) => c.points.length > 0);

  if (!hasData) {
    return (
      <div className="flex h-[280px] items-center justify-center text-sm text-muted-foreground">
        Run a backtest to see the equity curve
      </div>
    );
  }

  return (
    <div ref={containerRef} className="h-[280px] w-full rounded-md border border-border" />
  );
}
