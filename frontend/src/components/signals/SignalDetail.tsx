import type { Signal, ComponentScores } from "@/api/types";
import { cn, formatDecimal, formatDate } from "@/lib/utils";

interface SignalDetailProps {
  signal: Signal;
}

interface ScoreBarProps {
  label: string;
  value: string;
}

function ScoreBar({ label, value }: ScoreBarProps) {
  const num = Number(value);
  const pct = Number.isNaN(num) ? 0 : Math.min(Math.max(num * 100, 0), 100);

  const barColor =
    pct >= 60 ? "bg-success" : pct >= 40 ? "bg-warning" : "bg-destructive";

  return (
    <div className="flex flex-col gap-0.5">
      <div className="flex items-center justify-between">
        <span className="text-xs text-muted-foreground">{label}</span>
        <span className="text-xs font-medium tabular-nums text-foreground">
          {Number.isNaN(num) ? "--" : num.toFixed(3)}
        </span>
      </div>
      <div className="h-1 w-full overflow-hidden rounded-full bg-muted">
        <div
          className={cn("h-full rounded-full transition-all duration-300", barColor)}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

const SCORE_LABELS: { key: keyof ComponentScores; label: string }[] = [
  { key: "technical", label: "Technical" },
  { key: "macro", label: "Macro" },
  { key: "sentiment", label: "Sentiment" },
  { key: "cross_asset", label: "Cross-Asset" },
  { key: "meta_label", label: "Meta Label" },
  { key: "llm_modulation", label: "LLM Modulation" },
];

export function SignalDetail({ signal }: SignalDetailProps) {
  return (
    <div className="flex flex-col gap-3 border-t border-border pt-3">
      {/* Component scores */}
      <div className="flex flex-col gap-2">
        <span className="text-xs font-semibold text-foreground">
          Component Scores
        </span>
        {SCORE_LABELS.map(({ key, label }) => (
          <ScoreBar
            key={key}
            label={label}
            value={signal.component_scores[key]}
          />
        ))}
      </div>

      {/* Additional details */}
      <div className="grid grid-cols-2 gap-x-4 gap-y-1">
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">R:R</span>
          <span className="text-xs font-medium tabular-nums text-foreground">
            {formatDecimal(signal.risk_reward_ratio)}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Expected Value</span>
          <span className="text-xs font-medium tabular-nums text-foreground">
            {formatDecimal(signal.expected_value, 4)}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Timeframe</span>
          <span className="text-xs font-medium text-foreground">
            {signal.timeframe}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Expiry</span>
          <span className="text-xs font-medium text-foreground">
            {signal.expiry != null ? formatDate(signal.expiry) : "--"}
          </span>
        </div>
      </div>
    </div>
  );
}
