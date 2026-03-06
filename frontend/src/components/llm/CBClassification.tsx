import type { CBClassification as CBClassificationType } from "@/api/types";
import { cn, sentimentColor } from "@/lib/utils";

function labelBadgeClasses(label: string): string {
  switch (label) {
    case "hawkish":
      return "bg-destructive/15 text-destructive";
    case "dovish":
      return "bg-success/15 text-success";
    case "neutral":
    default:
      return "bg-muted text-muted-foreground";
  }
}

/** Map a score from -1..+1 to a percentage 0..100 for a bar gauge. */
function scoreToPercent(score: number): number {
  return ((score + 1) / 2) * 100;
}

interface CBClassificationProps {
  data: CBClassificationType | null;
}

export function CBClassification({ data }: CBClassificationProps) {
  if (data == null) {
    return (
      <div className="rounded-lg border border-border bg-card p-4">
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          Central Bank Classification
        </h3>
        <p className="text-xs text-muted-foreground">
          No CB statement available
        </p>
      </div>
    );
  }

  const pct = scoreToPercent(data.score);

  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        Central Bank Classification
      </h3>

      {/* Summary row */}
      <div className="mb-3 flex items-center gap-3">
        <span
          className={cn(
            "inline-block rounded px-2 py-0.5 text-xs font-semibold",
            labelBadgeClasses(data.label),
          )}
        >
          {data.label}
        </span>

        {/* Score gauge */}
        <div className="flex flex-1 items-center gap-2">
          <span className="text-[10px] text-muted-foreground">-1</span>
          <div className="relative h-2 flex-1 rounded-full bg-muted">
            <div
              className="absolute left-1/2 top-0 h-full w-px bg-border"
              aria-hidden="true"
            />
            <div
              className={cn(
                "absolute top-0 h-full rounded-full",
                data.score >= 0 ? "bg-destructive/60" : "bg-success/60",
              )}
              style={
                data.score >= 0
                  ? { left: "50%", width: `${pct - 50}%` }
                  : { left: `${pct}%`, width: `${50 - pct}%` }
              }
            />
            <div
              className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-foreground bg-card"
              style={{ left: `${pct}%` }}
            />
          </div>
          <span className="text-[10px] text-muted-foreground">+1</span>
        </div>

        <span className="text-xs tabular-nums text-foreground">
          {(data.confidence * 100).toFixed(0)}% conf.
        </span>
      </div>

      {/* Per-sentence breakdown */}
      {data.sentences.length > 0 && (
        <div className="max-h-40 overflow-auto">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-card">
              <tr className="border-b border-border text-left text-muted-foreground">
                <th className="px-2 py-1 font-medium">Sentence</th>
                <th className="px-2 py-1 font-medium">Label</th>
                <th className="px-2 py-1 text-right font-medium">Confidence</th>
              </tr>
            </thead>
            <tbody>
              {data.sentences.map((s, idx) => (
                <tr
                  key={idx}
                  className="border-b border-border/50 hover:bg-muted/30"
                >
                  <td className="max-w-[300px] truncate px-2 py-1 text-foreground">
                    {s.sentence}
                  </td>
                  <td className="px-2 py-1">
                    <span className={cn("font-medium", sentimentColor(s.label))}>
                      {s.label}
                    </span>
                  </td>
                  <td className="px-2 py-1 text-right tabular-nums text-muted-foreground">
                    {(s.confidence * 100).toFixed(0)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
