import { Radio } from "lucide-react";
import type { Signal } from "@/api/types";
import { SignalCard } from "@/components/signals/SignalCard";

interface SignalListProps {
  signals: Signal[];
  selectedSignalId: string | null;
  onSelectSignal: (id: string | null) => void;
}

export function SignalList({
  signals,
  selectedSignalId,
  onSelectSignal,
}: SignalListProps) {
  function handleClick(id: string) {
    onSelectSignal(selectedSignalId === id ? null : id);
  }

  return (
    <div className="flex h-full flex-col rounded-lg border border-border bg-card p-4">
      <div className="mb-3 flex items-center gap-2">
        <Radio className="h-4 w-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">Signals</h2>
        <span className="ml-auto rounded bg-muted px-1.5 py-0.5 text-xs font-medium tabular-nums text-muted-foreground">
          {signals.length}
        </span>
      </div>

      {signals.length === 0 ? (
        <div className="flex flex-1 items-center justify-center">
          <p className="text-sm text-muted-foreground">
            No signals generated. Current regime may not match any active
            strategy. Try running the pipeline when market conditions change.
          </p>
        </div>
      ) : (
        <div className="flex flex-1 flex-col gap-2 overflow-y-auto">
          {signals.map((signal) => (
            <SignalCard
              key={signal.id}
              signal={signal}
              isSelected={selectedSignalId === signal.id}
              onClick={handleClick}
            />
          ))}
        </div>
      )}
    </div>
  );
}
