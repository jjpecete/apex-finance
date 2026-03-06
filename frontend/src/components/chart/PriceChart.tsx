import { useEffect, useRef } from "react";
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
  type CandlestickSeriesPartialOptions,
  type LineSeriesPartialOptions,
  type Time,
} from "lightweight-charts";
import type { Candle, TechnicalIndicators, Signal } from "@/api/types";
import { formatDecimal } from "@/lib/utils";
import { calcEMA, calcBollingerBands } from "@/lib/indicators";
import { addSignalLines } from "@/components/chart/SignalOverlay";

/* ------------------------------------------------------------------ */
/*  Styling constants                                                  */
/* ------------------------------------------------------------------ */

const BG_COLOR = "#09090b";
const TEXT_COLOR = "#a1a1aa";
const GRID_COLOR = "#27272a";
const BORDER_COLOR = "#27272a";

const CANDLE_UP = "#22c55e";
const CANDLE_DOWN = "#ef4444";
const CANDLE_WICK_UP = "#22c55e";
const CANDLE_WICK_DOWN = "#ef4444";

const BB_UPPER_COLOR = "#8b5cf6"; // violet-500
const BB_MIDDLE_COLOR = "#a78bfa"; // violet-400
const BB_LOWER_COLOR = "#8b5cf6"; // violet-500
const EMA50_COLOR = "#f59e0b"; // amber-500
const EMA200_COLOR = "#ec4899"; // pink-500

/* ------------------------------------------------------------------ */
/*  Props                                                              */
/* ------------------------------------------------------------------ */

interface PriceChartProps {
  candles: Candle[];
  indicators: TechnicalIndicators | undefined;
  visibleIndicators: Set<string>;
  signals: Signal[];
}

/* ------------------------------------------------------------------ */
/*  Helpers                                                            */
/* ------------------------------------------------------------------ */

function toChartTime(timestamp: string): Time {
  const d = new Date(timestamp);
  // Shift UTC -> local so the chart axis shows local hours.
  // getTimezoneOffset() returns minutes, negative for zones ahead of UTC,
  // so subtracting it adds the correct offset.
  return (Math.floor(d.getTime() / 1000) - d.getTimezoneOffset() * 60) as unknown as Time;
}

/* ------------------------------------------------------------------ */
/*  Sub-indicator text panel                                           */
/* ------------------------------------------------------------------ */

function SubIndicatorValues({
  indicators,
  visibleIndicators,
}: {
  indicators: TechnicalIndicators | undefined;
  visibleIndicators: Set<string>;
}) {
  if (!indicators) return null;

  const items: { label: string; key: string; value: string }[] = [];

  if (visibleIndicators.has("rsi")) {
    items.push({ label: "RSI(14)", key: "rsi", value: formatDecimal(indicators.rsi_14) });
  }
  if (visibleIndicators.has("macd")) {
    items.push(
      { label: "MACD", key: "macd-line", value: formatDecimal(indicators.macd_line, 5) },
      { label: "Signal", key: "macd-sig", value: formatDecimal(indicators.macd_signal, 5) },
      { label: "Hist", key: "macd-hist", value: formatDecimal(indicators.macd_histogram, 5) },
    );
  }
  if (visibleIndicators.has("stoch")) {
    items.push(
      { label: "Stoch %K", key: "stoch-k", value: formatDecimal(indicators.stoch_k) },
      { label: "Stoch %D", key: "stoch-d", value: formatDecimal(indicators.stoch_d) },
    );
  }
  if (visibleIndicators.has("adx")) {
    items.push({ label: "ADX(14)", key: "adx", value: formatDecimal(indicators.adx_14) });
  }

  if (items.length === 0) return null;

  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 px-3 py-2 text-xs text-muted-foreground border-t border-border">
      {items.map((item) => (
        <span key={item.key}>
          <span className="font-medium text-foreground">{item.label}:</span>{" "}
          {item.value}
        </span>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  PriceChart component                                               */
/* ------------------------------------------------------------------ */

export function PriceChart({
  candles,
  indicators,
  visibleIndicators,
  signals,
}: PriceChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeSeriesRef = useRef<ISeriesApi<"Histogram"> | null>(null);

  /* ---- Create / destroy chart ---- */
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const chart = createChart(container, {
      layout: {
        background: { color: BG_COLOR },
        textColor: TEXT_COLOR,
      },
      grid: {
        vertLines: { color: GRID_COLOR },
        horzLines: { color: GRID_COLOR },
      },
      rightPriceScale: {
        borderColor: BORDER_COLOR,
      },
      timeScale: {
        borderColor: BORDER_COLOR,
        timeVisible: true,
        secondsVisible: false,
      },
      crosshair: {
        horzLine: { color: GRID_COLOR },
        vertLine: { color: GRID_COLOR },
      },
      width: container.clientWidth,
      height: container.clientHeight,
    });

    chartRef.current = chart;

    chart.priceScale("right").applyOptions({
      mode: 0,
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: CANDLE_UP,
      downColor: CANDLE_DOWN,
      borderVisible: false,
      wickUpColor: CANDLE_WICK_UP,
      wickDownColor: CANDLE_WICK_DOWN,
      priceFormat: { type: "price", precision: 5, minMove: 0.00001 },
    } satisfies CandlestickSeriesPartialOptions);

    candleSeriesRef.current = candleSeries;

    /* ---- Volume histogram (bottom 20%) ---- */
    const volumeSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: "volume" },
      priceScaleId: "volume",
      color: "#26a69a80",
    });
    chart.priceScale("volume").applyOptions({
      scaleMargins: { top: 0.8, bottom: 0 },
      borderVisible: false,
    });
    volumeSeriesRef.current = volumeSeries;

    /* ---- Responsive resize ---- */
    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (entry) {
        const { width, height } = entry.contentRect;
        chart.resize(width, height);
      }
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      chart.remove();
      chartRef.current = null;
      candleSeriesRef.current = null;
      volumeSeriesRef.current = null;
    };
  }, []);

  /* ---- Update candle data ---- */
  useEffect(() => {
    const series = candleSeriesRef.current;
    if (!series || candles.length === 0) return;

    const data = candles.map((c) => ({
      time: toChartTime(c.timestamp),
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));

    series.setData(data);

    /* ---- Volume bars ---- */
    const volumeData = candles
      .filter((c) => c.volume != null && c.volume > 0)
      .map((c) => ({
        time: toChartTime(c.timestamp),
        value: c.volume!,
        color: c.close >= c.open ? "#22c55e40" : "#ef444440",
      }));
    if (volumeData.length > 0) {
      volumeSeriesRef.current?.setData(volumeData);
    }

    chartRef.current?.timeScale().fitContent();
  }, [candles]);

  /* ---- Overlay indicator line series (calculated client-side) ---- */
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart || candles.length === 0) return;

    const closes = candles.map((c) => c.close);
    const times = candles.map((c) => toChartTime(c.timestamp));
    const overlaySeriesList: ISeriesApi<"Line">[] = [];

    function addOverlaySeries(
      values: (number | null)[],
      opts: LineSeriesPartialOptions,
    ) {
      const lineData: { time: Time; value: number }[] = [];
      for (let i = 0; i < values.length; i++) {
        const t = times[i];
        if (values[i] != null && t != null) {
          lineData.push({ time: t, value: values[i]! });
        }
      }
      if (lineData.length === 0) return;
      const s = chart!.addSeries(LineSeries, opts);
      s.setData(lineData);
      overlaySeriesList.push(s);
    }

    /* Bollinger Bands */
    if (visibleIndicators.has("bb")) {
      const bb = calcBollingerBands(closes, 20, 2);
      addOverlaySeries(bb.upper, {
        color: BB_UPPER_COLOR,
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      addOverlaySeries(bb.middle, {
        color: BB_MIDDLE_COLOR,
        lineWidth: 1,
        lineStyle: 2,
        priceLineVisible: false,
        lastValueVisible: false,
      });
      addOverlaySeries(bb.lower, {
        color: BB_LOWER_COLOR,
        lineWidth: 1,
        priceLineVisible: false,
        lastValueVisible: false,
      });
    }

    /* EMA 50 */
    if (visibleIndicators.has("ema50")) {
      const ema50 = calcEMA(closes, 50);
      addOverlaySeries(ema50, {
        color: EMA50_COLOR,
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: true,
        title: "EMA50",
      });
    }

    /* EMA 200 */
    if (visibleIndicators.has("ema200")) {
      const ema200 = calcEMA(closes, 200);
      addOverlaySeries(ema200, {
        color: EMA200_COLOR,
        lineWidth: 2,
        priceLineVisible: false,
        lastValueVisible: true,
        title: "EMA200",
      });
    }

    return () => {
      for (const s of overlaySeriesList) {
        chart.removeSeries(s);
      }
    };
  }, [candles, visibleIndicators]);

  /* ---- Signal price lines ---- */
  useEffect(() => {
    const chart = chartRef.current;
    const series = candleSeriesRef.current;
    if (!chart || !series) return;

    const handle = addSignalLines(chart, series, signals);
    return () => handle.remove();
  }, [signals]);

  return (
    <div className="flex flex-col">
      <div ref={containerRef} className="h-[400px] w-full" />
      <SubIndicatorValues
        indicators={indicators}
        visibleIndicators={visibleIndicators}
      />
    </div>
  );
}
