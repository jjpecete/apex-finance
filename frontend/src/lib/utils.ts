import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

/** Merge class names with Tailwind conflict resolution. */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

/* ------------------------------------------------------------------ */
/*  Number / date formatters                                          */
/* ------------------------------------------------------------------ */

const DASH = "--";

/**
 * Format a numeric string to a fixed number of decimal places.
 * Returns "--" for null / undefined / non-numeric values.
 */
export function formatDecimal(
  value: string | null | undefined,
  decimals = 2
): string {
  if (value == null || value === "") return DASH;
  const num = Number(value);
  if (Number.isNaN(num)) return DASH;
  return num.toFixed(decimals);
}

/**
 * Format a numeric string as a percentage (e.g. "12.34%").
 * Expects the value to already be in percent form (not a 0-1 ratio).
 */
export function formatPercent(
  value: string | null | undefined,
  decimals = 2
): string {
  if (value == null || value === "") return DASH;
  const num = Number(value);
  if (Number.isNaN(num)) return DASH;
  return `${num.toFixed(decimals)}%`;
}

/**
 * Format a numeric string as USD currency.
 */
export function formatCurrency(value: string | null | undefined): string {
  if (value == null || value === "") return DASH;
  const num = Number(value);
  if (Number.isNaN(num)) return DASH;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

/**
 * Format an ISO date string to a locale date (e.g. "Mar 5, 2026").
 */
export function formatDate(value: string | null | undefined): string {
  if (value == null || value === "") return DASH;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return DASH;
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

/**
 * Format an ISO date string to a locale time (e.g. "14:32:05").
 */
export function formatTime(value: string | null | undefined): string {
  if (value == null || value === "") return DASH;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return DASH;
  return date.toLocaleTimeString("en-US", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}

/* ------------------------------------------------------------------ */
/*  Color utilities (return Tailwind CSS class names)                  */
/* ------------------------------------------------------------------ */

export function regimeColor(regime: string): string {
  switch (regime) {
    case "trending":
      return "text-trending";
    case "ranging":
      return "text-ranging";
    case "volatile":
      return "text-volatile";
    case "uncertain":
    default:
      return "text-uncertain";
  }
}

export function sentimentColor(label: string): string {
  switch (label) {
    case "positive":
    case "dovish":
      return "text-success";
    case "negative":
    case "hawkish":
      return "text-destructive";
    case "neutral":
    default:
      return "text-muted-foreground";
  }
}

export function statusColor(status: string): string {
  switch (status) {
    case "approved":
    case "completed":
      return "text-success";
    case "rejected":
    case "error":
      return "text-destructive";
    case "generated":
    case "filtered":
    case "skipped":
      return "text-warning";
    default:
      return "text-muted-foreground";
  }
}

export function impactColor(impact: string): string {
  switch (impact) {
    case "High":
      return "text-destructive";
    case "Medium":
      return "text-warning";
    case "Low":
    default:
      return "text-muted-foreground";
  }
}

export function directionColor(direction: string): string {
  switch (direction) {
    case "LONG":
      return "text-long";
    case "SHORT":
      return "text-short";
    default:
      return "text-muted-foreground";
  }
}

/* ------------------------------------------------------------------ */
/*  Polling intervals                                                  */
/* ------------------------------------------------------------------ */

function envNumber(key: string, fallback: number): number {
  const raw = import.meta.env[key] as string | undefined;
  if (raw == null || raw === "") return fallback;
  const parsed = Number(raw);
  return Number.isNaN(parsed) ? fallback : parsed;
}

export const POLLING = {
  /** Fast polling — 5 seconds (candles, portfolio). */
  FAST: envNumber("VITE_POLLING_FAST", 5_000),
  /** Medium polling — 30 seconds (health, signals). */
  MEDIUM: envNumber("VITE_POLLING_MEDIUM", 30_000),
  /** Slow polling — 60 seconds (macro, calendar). */
  SLOW: envNumber("VITE_POLLING_SLOW", 60_000),
} as const;
