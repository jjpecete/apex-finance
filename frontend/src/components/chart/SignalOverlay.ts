import type {
  IChartApi,
  ISeriesApi,
  SeriesType,
  IPriceLine,
} from "lightweight-charts";
import { LineStyle } from "lightweight-charts";
import type { Signal } from "@/api/types";

/** Color constants for signal level lines. */
const ENTRY_COLOR = "#3b82f6"; // blue-500
const STOP_LOSS_COLOR = "#ef4444"; // red-500
const TAKE_PROFIT_COLOR = "#22c55e"; // green-500

interface SignalLinesHandle {
  /** Remove all price lines created by this handle. */
  remove: () => void;
}

/**
 * Add horizontal price lines for each signal's entry, stop-loss, and
 * take-profit levels onto the given candlestick series.
 *
 * Returns a handle whose `remove()` method cleans up all created lines.
 */
export function addSignalLines(
  _chart: IChartApi,
  series: ISeriesApi<SeriesType>,
  signals: Signal[],
): SignalLinesHandle {
  const lines: IPriceLine[] = [];

  for (const signal of signals) {
    const entry = Number(signal.entry_price);
    const sl = Number(signal.stop_loss);
    const tp = Number(signal.take_profit);

    if (!Number.isNaN(entry)) {
      lines.push(
        series.createPriceLine({
          price: entry,
          color: ENTRY_COLOR,
          lineWidth: 1,
          lineStyle: LineStyle.Solid,
          axisLabelVisible: true,
          title: `${signal.direction} Entry`,
        }),
      );
    }

    if (!Number.isNaN(sl)) {
      lines.push(
        series.createPriceLine({
          price: sl,
          color: STOP_LOSS_COLOR,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: "SL",
        }),
      );
    }

    if (!Number.isNaN(tp)) {
      lines.push(
        series.createPriceLine({
          price: tp,
          color: TAKE_PROFIT_COLOR,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: "TP",
        }),
      );
    }
  }

  return {
    remove() {
      for (const line of lines) {
        series.removePriceLine(line);
      }
      lines.length = 0;
    },
  };
}
