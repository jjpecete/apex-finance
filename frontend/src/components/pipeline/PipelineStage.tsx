import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import type { PipelineStage as PipelineStageType } from "@/api/types";
import { cn, statusColor } from "@/lib/utils";

interface PipelineStageProps {
  stage: PipelineStageType;
}

function formatStageName(name: string): string {
  return name
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function formatDuration(ms: number): string {
  if (ms < 1000) return `${ms}ms`;
  return `${(ms / 1000).toFixed(2)}s`;
}

function statusBadgeClasses(status: string): string {
  switch (status) {
    case "completed":
      return "bg-success/15 text-success border-success/30";
    case "filtered":
      return "bg-warning/15 text-warning border-warning/30";
    case "skipped":
      return "bg-muted text-muted-foreground border-border";
    case "error":
      return "bg-destructive/15 text-destructive border-destructive/30";
    default:
      return "bg-muted text-muted-foreground border-border";
  }
}

export function PipelineStage({ stage }: PipelineStageProps) {
  const [expanded, setExpanded] = useState(false);
  const outputEntries = Object.entries(stage.outputs);
  const hasOutputs = outputEntries.length > 0;

  return (
    <div className="flex flex-col rounded-md border border-border bg-card/50 p-3">
      <button
        type="button"
        className="flex items-center justify-between"
        onClick={() => setExpanded((prev) => !prev)}
        disabled={!hasOutputs}
      >
        <div className="flex items-center gap-2">
          {hasOutputs ? (
            expanded ? (
              <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
            ) : (
              <ChevronRight className="h-3.5 w-3.5 text-muted-foreground" />
            )
          ) : (
            <span className="inline-block w-3.5" />
          )}
          <span className="text-sm font-medium text-foreground">
            {formatStageName(stage.name)}
          </span>
        </div>

        <div className="flex items-center gap-3">
          <span className="text-xs tabular-nums text-muted-foreground">
            {formatDuration(stage.duration_ms)}
          </span>
          <span
            className={cn(
              "inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-semibold capitalize",
              statusBadgeClasses(stage.status),
            )}
          >
            {stage.status}
          </span>
        </div>
      </button>

      {/* Filter reason */}
      {stage.filter_reason != null && (
        <p className="mt-1.5 pl-5.5 text-xs text-muted-foreground">
          {stage.filter_reason}
        </p>
      )}

      {/* Expandable outputs */}
      {expanded && hasOutputs && (
        <div className="mt-2 flex flex-col gap-1 border-t border-border pt-2 pl-5.5">
          {outputEntries.map(([key, value]) => (
            <div key={key} className="flex items-start justify-between gap-4">
              <span className="text-xs text-muted-foreground">{key}</span>
              <span className={cn("text-xs font-medium tabular-nums text-foreground text-right", statusColor(String(value)))}>
                {typeof value === "object"
                  ? JSON.stringify(value)
                  : String(value)}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
