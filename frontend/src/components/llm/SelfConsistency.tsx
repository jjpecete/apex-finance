import type { SelfConsistencyResult } from "@/api/types";
import { cn } from "@/lib/utils";
import { Check, X } from "lucide-react";

interface SelfConsistencyProps {
  data: SelfConsistencyResult | null;
}

export function SelfConsistency({ data }: SelfConsistencyProps) {
  if (data == null) {
    return (
      <div className="rounded-lg border border-border bg-card p-4">
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          Self-Consistency
        </h3>
        <p className="text-xs text-muted-foreground">
          Self-consistency not available
        </p>
      </div>
    );
  }

  const agreedRuns = Math.round(data.agreement * data.n_runs);
  const agreementPct = (data.agreement * 100).toFixed(0);

  return (
    <div className="rounded-lg border border-border bg-card p-4">
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
        Self-Consistency
      </h3>

      <div className="flex flex-wrap items-center gap-3">
        {/* Number of runs */}
        <div className="flex items-center gap-1.5">
          <span className="text-xs text-muted-foreground">Runs:</span>
          <span className="text-sm font-semibold tabular-nums text-foreground">
            {data.n_runs}
          </span>
        </div>

        {/* Agreement */}
        <div className="flex items-center gap-1.5">
          <span className="text-xs text-muted-foreground">Agreement:</span>
          <span className="text-sm font-semibold tabular-nums text-foreground">
            {agreedRuns}/{data.n_runs} ({agreementPct}%)
          </span>
        </div>

        {/* Majority label */}
        <span className="rounded bg-muted px-2 py-0.5 text-xs font-medium text-foreground">
          {data.label}
        </span>

        {/* Pass / fail badge */}
        <span
          className={cn(
            "inline-flex items-center gap-1 rounded px-2 py-0.5 text-xs font-semibold",
            data.passed
              ? "bg-success/15 text-success"
              : "bg-destructive/15 text-destructive",
          )}
        >
          {data.passed ? (
            <>
              <Check className="h-3 w-3" /> Passed
            </>
          ) : (
            <>
              <X className="h-3 w-3" /> Failed
            </>
          )}
        </span>
      </div>
    </div>
  );
}
