import type { ConfidenceModulation as ConfidenceModulationType } from "@/api/types";
import { cn } from "@/lib/utils";
import { AlertTriangle, ArrowRight } from "lucide-react";

function barColor(value: number): string {
  if (value > 0) return "bg-success";
  if (value < 0) return "bg-destructive";
  return "bg-muted-foreground";
}

interface ContributionBarProps {
  label: string;
  value: number;
}

function ContributionBar({ label, value }: ContributionBarProps) {
  // Map contribution from roughly -0.5..+0.5 to bar width from center
  const pct = Math.min(Math.abs(value) * 100, 50);
  const isPositive = value >= 0;

  return (
    <div className="flex items-center gap-2">
      <span className="w-28 shrink-0 text-right text-[10px] text-muted-foreground">
        {label}
      </span>
      <div className="relative h-2 flex-1 rounded-full bg-muted">
        <div
          className="absolute left-1/2 top-0 h-full w-px bg-border"
          aria-hidden="true"
        />
        <div
          className={cn("absolute top-0 h-full rounded-full", barColor(value))}
          style={
            isPositive
              ? { left: "50%", width: `${pct}%` }
              : { left: `${50 - pct}%`, width: `${pct}%` }
          }
        />
      </div>
      <span
        className={cn(
          "w-12 shrink-0 text-right text-[10px] font-medium tabular-nums",
          value > 0
            ? "text-success"
            : value < 0
              ? "text-destructive"
              : "text-muted-foreground",
        )}
      >
        {value >= 0 ? "+" : ""}
        {(value * 100).toFixed(1)}%
      </span>
    </div>
  );
}

interface ConfidenceModulationProps {
  data: ConfidenceModulationType | null;
}

export function ConfidenceModulation({ data }: ConfidenceModulationProps) {
  if (data == null) {
    return (
      <div className="rounded-lg border border-border bg-card p-4">
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          Confidence Modulation
        </h3>
        <p className="text-xs text-muted-foreground">No modulation applied</p>
      </div>
    );
  }

  if (data.skipped) {
    return (
      <div className="rounded-lg border border-border bg-card p-4">
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          Confidence Modulation
        </h3>
        <div className="flex items-center gap-2 rounded bg-warning/10 px-3 py-2">
          <AlertTriangle className="h-4 w-4 shrink-0 text-warning" />
          <span className="text-xs text-warning">
            {data.skip_reason ?? "Modulation skipped"}
          </span>
        </div>
      </div>
    );
  }

  const delta = data.adjustment;
  const deltaStr = `${delta >= 0 ? "+" : ""}${(delta * 100).toFixed(1)}%`;

  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        Confidence Modulation
      </h3>

      {/* Base -> Final with arrow */}
      <div className="mb-3 flex items-center gap-2">
        <div className="flex flex-col items-center">
          <span className="text-[10px] text-muted-foreground">Base</span>
          <span className="text-lg font-semibold tabular-nums text-foreground">
            {(data.base_confidence * 100).toFixed(1)}%
          </span>
        </div>

        <div className="flex flex-col items-center">
          <span
            className={cn(
              "text-[10px] font-medium tabular-nums",
              delta > 0
                ? "text-success"
                : delta < 0
                  ? "text-destructive"
                  : "text-muted-foreground",
            )}
          >
            {deltaStr}
          </span>
          <ArrowRight className="h-4 w-4 text-muted-foreground" />
        </div>

        <div className="flex flex-col items-center">
          <span className="text-[10px] text-muted-foreground">Final</span>
          <span className="text-lg font-bold tabular-nums text-primary">
            {(data.final_confidence * 100).toFixed(1)}%
          </span>
        </div>
      </div>

      {/* Contribution breakdown bars */}
      <div className="flex flex-col gap-1.5">
        <ContributionBar label="CB Statement" value={data.cb_contribution} />
        <ContributionBar label="Sentiment" value={data.sentiment_contribution} />
        <ContributionBar label="Consistency" value={data.consistency_contribution} />
      </div>
    </div>
  );
}
