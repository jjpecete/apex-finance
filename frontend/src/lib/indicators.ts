/* ------------------------------------------------------------------ */
/*  Client-side technical indicator calculations                       */
/* ------------------------------------------------------------------ */

/**
 * Exponential Moving Average.
 * The first EMA value is the SMA of the first `period` closes.
 */
export function calcEMA(
  closes: number[],
  period: number,
): (number | null)[] {
  const result: (number | null)[] = [];
  const k = 2 / (period + 1);
  let ema: number | null = null;

  for (let i = 0; i < closes.length; i++) {
    if (i < period - 1) {
      result.push(null);
    } else if (ema === null) {
      // First EMA = SMA of first `period` values
      let sum = 0;
      for (let j = i - period + 1; j <= i; j++) {
        sum += closes[j] ?? 0;
      }
      ema = sum / period;
      result.push(ema);
    } else {
      ema = (closes[i] ?? 0) * k + ema * (1 - k);
      result.push(ema);
    }
  }
  return result;
}

/**
 * Simple Moving Average.
 */
export function calcSMA(
  closes: number[],
  period: number,
): (number | null)[] {
  const result: (number | null)[] = [];
  for (let i = 0; i < closes.length; i++) {
    if (i < period - 1) {
      result.push(null);
      continue;
    }
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) {
      sum += closes[j] ?? 0;
    }
    result.push(sum / period);
  }
  return result;
}

/**
 * Bollinger Bands (SMA-based middle band with standard deviation bands).
 */
export function calcBollingerBands(
  closes: number[],
  period: number = 20,
  stdDev: number = 2,
): {
  upper: (number | null)[];
  middle: (number | null)[];
  lower: (number | null)[];
} {
  const middle = calcSMA(closes, period);
  const upper: (number | null)[] = [];
  const lower: (number | null)[] = [];

  for (let i = 0; i < closes.length; i++) {
    const m = middle[i];
    if (m == null || i < period - 1) {
      upper.push(null);
      lower.push(null);
      continue;
    }
    // Calculate standard deviation over the window
    let sumSq = 0;
    for (let j = i - period + 1; j <= i; j++) {
      const diff = (closes[j] ?? 0) - m;
      sumSq += diff * diff;
    }
    const std = Math.sqrt(sumSq / period);
    upper.push(m + stdDev * std);
    lower.push(m - stdDev * std);
  }

  return { upper, middle, lower };
}

/**
 * Relative Strength Index (Wilder-smoothed).
 */
export function calcRSI(
  closes: number[],
  period: number = 14,
): (number | null)[] {
  const result: (number | null)[] = [null]; // First element has no change
  if (closes.length < 2) return result;

  const gains: number[] = [];
  const losses: number[] = [];

  for (let i = 1; i < closes.length; i++) {
    const change = (closes[i] ?? 0) - (closes[i - 1] ?? 0);
    gains.push(change > 0 ? change : 0);
    losses.push(change < 0 ? -change : 0);

    if (i < period) {
      result.push(null);
      continue;
    }

    if (i === period) {
      // First RSI: simple average
      let avgGain = 0;
      let avgLoss = 0;
      for (let j = 0; j < period; j++) {
        avgGain += gains[j] ?? 0;
        avgLoss += losses[j] ?? 0;
      }
      avgGain /= period;
      avgLoss /= period;
      const rs = avgLoss === 0 ? 100 : avgGain / avgLoss;
      result.push(100 - 100 / (1 + rs));
    } else {
      // Subsequent: smoothed average over the window
      let avgGain = 0;
      let avgLoss = 0;
      for (let j = i - period; j < i; j++) {
        avgGain += gains[j] ?? 0;
        avgLoss += losses[j] ?? 0;
      }
      avgGain /= period;
      avgLoss /= period;
      const rs = avgLoss === 0 ? 100 : avgGain / avgLoss;
      result.push(100 - 100 / (1 + rs));
    }
  }
  return result;
}
