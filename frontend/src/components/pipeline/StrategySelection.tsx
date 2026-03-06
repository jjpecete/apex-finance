interface ExcludedStrategy {
  strategy: string;
  reason: string;
}

interface StrategySelectionProps {
  outputs: Record<string, unknown>;
}

function parseStringArray(value: unknown): string[] {
  if (Array.isArray(value)) {
    return value.filter((v): v is string => typeof v === "string");
  }
  return [];
}

function parseExcluded(value: unknown): ExcludedStrategy[] {
  if (!Array.isArray(value)) return [];
  return value.filter(
    (v): v is ExcludedStrategy =>
      typeof v === "object" &&
      v != null &&
      "strategy" in v &&
      "reason" in v &&
      typeof (v as ExcludedStrategy).strategy === "string" &&
      typeof (v as ExcludedStrategy).reason === "string",
  );
}

export function StrategySelection({ outputs }: StrategySelectionProps) {
  const active = parseStringArray(outputs.active);
  const excluded = parseExcluded(outputs.excluded);

  if (active.length === 0 && excluded.length === 0) {
    return (
      <div className="text-xs text-muted-foreground">
        No strategy selection data
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2">
      {/* Active strategies */}
      {active.length > 0 && (
        <div className="flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">Active</span>
          <div className="flex flex-wrap gap-1">
            {active.map((name) => (
              <span
                key={name}
                className="inline-flex items-center rounded-full border border-success/30 bg-success/15 px-2 py-0.5 text-xs font-medium text-success"
              >
                {name}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Excluded strategies */}
      {excluded.length > 0 && (
        <div className="flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">Excluded</span>
          {excluded.map((entry) => (
            <div key={entry.strategy} className="flex items-center gap-2">
              <span className="text-xs font-medium text-foreground">
                {entry.strategy}
              </span>
              <span className="text-xs text-muted-foreground">
                {entry.reason}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
