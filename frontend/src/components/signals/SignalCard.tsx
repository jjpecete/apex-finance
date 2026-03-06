import { ArrowUp, ArrowDown, ChevronDown, ChevronRight } from "lucide-react";
import type { Signal } from "@/api/types";
import { cn, formatDecimal, directionColor, statusColor } from "@/lib/utils";
import { RegimeBadge } from "@/components/regime/RegimeBadge";
import { SignalDetail } from "@/components/signals/SignalDetail";

interface SignalCardProps {
  signal: Signal;
  isSelected: boolean;
  onClick: (id: string) => void;
}

function statusPillClasses(status: Signal["status"]): string {
  switch (status) {
    case "generated":
      return "bg-warning/15 text-warning border-warning/30";
    case "approved":
      return "bg-success/15 text-success border-success/30";
    case "rejected":
      return "bg-destructive/15 text-destructive border-destructive/30";
  }
}

export function SignalCard({ signal, isSelected, onClick }: SignalCardProps) {
  const confidenceNum = Number(signal.confidence);
  const confidencePct = Number.isNaN(confidenceNum)
    ? 0
    : Math.min(Math.max(confidenceNum * 100, 0), 100);

  const DirectionIcon = signal.direction === "LONG" ? ArrowUp : ArrowDown;
  const ExpandIcon = isSelected ? ChevronDown : ChevronRight;

  return (
    <div
      className={cn(
        "flex flex-col rounded-lg border border-border bg-card p-3 transition-colors",
        isSelected && "border-primary/50",
      )}
    >
      {/* Clickable header */}
      <button
        type="button"
        onClick={() => onClick(signal.id)}
        className="flex w-full items-center gap-3 text-left"
      >
        {/* Direction icon */}
        <DirectionIcon
          className={cn("h-5 w-5 shrink-0", directionColor(signal.direction))}
        />

        {/* Main info */}
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <div className="flex items-center gap-2">
            {/* Strategy badge */}
            <span className="rounded bg-muted px-1.5 py-0.5 text-xs font-medium text-foreground">
              {signal.strategy_id}
            </span>

            {/* Status pill */}
            <span
              className={cn(
                "inline-flex items-center rounded-full border px-1.5 py-0.5 text-xs font-medium capitalize",
                statusPillClasses(signal.status),
              )}
            >
              {signal.status}
            </span>

            {/* Regime badge */}
            <RegimeBadge regime={signal.regime} />
          </div>

          {/* Prices row */}
          <div className="flex items-center gap-3 text-xs text-muted-foreground">
            <span>
              Entry{" "}
              <span className="font-medium tabular-nums text-foreground">
                {formatDecimal(signal.entry_price, 5)}
              </span>
            </span>
            <span>
              SL{" "}
              <span className={cn("font-medium tabular-nums", statusColor("rejected"))}>
                {formatDecimal(signal.stop_loss, 5)}
              </span>
            </span>
            <span>
              TP{" "}
              <span className={cn("font-medium tabular-nums", statusColor("approved"))}>
                {formatDecimal(signal.take_profit, 5)}
              </span>
            </span>
          </div>
        </div>

        {/* Confidence bar */}
        <div className="flex w-16 shrink-0 flex-col items-end gap-0.5">
          <span className="text-xs font-medium tabular-nums text-foreground">
            {confidencePct.toFixed(0)}%
          </span>
          <div className="h-1 w-full overflow-hidden rounded-full bg-muted">
            <div
              className={cn(
                "h-full rounded-full transition-all duration-300",
                confidencePct >= 60
                  ? "bg-success"
                  : confidencePct >= 40
                    ? "bg-warning"
                    : "bg-destructive",
              )}
              style={{ width: `${confidencePct}%` }}
            />
          </div>
        </div>

        {/* Expand indicator */}
        <ExpandIcon className="h-4 w-4 shrink-0 text-muted-foreground" />
      </button>

      {/* Expanded detail */}
      {isSelected && (
        <div className="mt-3">
          <SignalDetail signal={signal} />
        </div>
      )}
    </div>
  );
}
