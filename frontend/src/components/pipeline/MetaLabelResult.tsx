interface MetaLabelResultProps {
  outputs: Record<string, unknown>;
  filterReason: string | null;
}

export function MetaLabelResult({ outputs, filterReason }: MetaLabelResultProps) {
  const candidatesEvaluated =
    typeof outputs.candidates_evaluated === "number"
      ? outputs.candidates_evaluated
      : null;
  const candidatesProduced =
    typeof outputs.candidates_produced === "number"
      ? outputs.candidates_produced
      : null;

  return (
    <div className="flex flex-col gap-1.5">
      {candidatesEvaluated != null && (
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">
            Candidates Evaluated
          </span>
          <span className="text-xs font-medium tabular-nums text-foreground">
            {candidatesEvaluated}
          </span>
        </div>
      )}
      {candidatesProduced != null && (
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">
            Candidates Produced
          </span>
          <span className="text-xs font-medium tabular-nums text-foreground">
            {candidatesProduced}
          </span>
        </div>
      )}
      {filterReason != null && (
        <p className="text-xs text-warning">{filterReason}</p>
      )}
      {candidatesEvaluated == null && candidatesProduced == null && filterReason == null && (
        <span className="text-xs text-muted-foreground">
          No meta-label data
        </span>
      )}
    </div>
  );
}
