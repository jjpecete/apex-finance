import type { SentimentDetail } from "@/api/types";
import { cn, sentimentColor } from "@/lib/utils";

function labelBadgeClasses(label: string): string {
  switch (label) {
    case "positive":
      return "bg-success/15 text-success";
    case "negative":
      return "bg-destructive/15 text-destructive";
    case "neutral":
    default:
      return "bg-muted text-muted-foreground";
  }
}

/** Map a score from -1..+1 to a percentage 0..100 for bar width. */
function scoreToPercent(score: number): number {
  return ((score + 1) / 2) * 100;
}

interface FinBERTBreakdownProps {
  details: SentimentDetail[];
  aggregate: number | null;
}

export function FinBERTBreakdown({ details, aggregate }: FinBERTBreakdownProps) {
  if (details.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-card p-4">
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          FinBERT Sentiment
        </h3>
        <p className="text-xs text-muted-foreground">No headlines analyzed</p>
      </div>
    );
  }

  const aggPct = aggregate != null ? scoreToPercent(aggregate) : 50;
  const aggLabel =
    aggregate != null
      ? aggregate > 0.1
        ? "positive"
        : aggregate < -0.1
          ? "negative"
          : "neutral"
      : "neutral";

  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        FinBERT Sentiment
      </h3>

      {/* Aggregate score */}
      {aggregate != null && (
        <div className="mb-3 flex items-center gap-2">
          <span className="text-xs text-muted-foreground">Aggregate:</span>
          <span className="text-[10px] text-muted-foreground">-1</span>
          <div className="relative h-2 flex-1 rounded-full bg-muted">
            <div
              className="absolute left-1/2 top-0 h-full w-px bg-border"
              aria-hidden="true"
            />
            <div
              className={cn(
                "absolute top-0 h-full rounded-full",
                aggregate >= 0 ? "bg-success/60" : "bg-destructive/60",
              )}
              style={
                aggregate >= 0
                  ? { left: "50%", width: `${aggPct - 50}%` }
                  : { left: `${aggPct}%`, width: `${50 - aggPct}%` }
              }
            />
            <div
              className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-foreground bg-card"
              style={{ left: `${aggPct}%` }}
            />
          </div>
          <span className="text-[10px] text-muted-foreground">+1</span>
          <span
            className={cn("text-xs font-medium tabular-nums", sentimentColor(aggLabel))}
          >
            {aggregate.toFixed(2)}
          </span>
        </div>
      )}

      {/* Per-headline list */}
      <div className="max-h-48 space-y-1.5 overflow-auto">
        {details.map((d, idx) => {
          const pct = scoreToPercent(d.score);
          return (
            <div
              key={idx}
              className="flex items-center gap-2 rounded border border-border/50 px-2 py-1.5"
            >
              <span className="min-w-0 flex-1 truncate text-xs text-foreground">
                {d.headline}
              </span>

              {/* Score bar */}
              <div className="relative h-1.5 w-16 shrink-0 rounded-full bg-muted">
                <div
                  className="absolute left-1/2 top-0 h-full w-px bg-border"
                  aria-hidden="true"
                />
                <div
                  className={cn(
                    "absolute top-0 h-full rounded-full",
                    d.score >= 0 ? "bg-success/60" : "bg-destructive/60",
                  )}
                  style={
                    d.score >= 0
                      ? { left: "50%", width: `${pct - 50}%` }
                      : { left: `${pct}%`, width: `${50 - pct}%` }
                  }
                />
              </div>

              <span
                className={cn(
                  "shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold",
                  labelBadgeClasses(d.label),
                )}
              >
                {d.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
