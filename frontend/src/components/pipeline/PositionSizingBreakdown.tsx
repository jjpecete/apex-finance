interface PositionSizingBreakdownProps {
  outputs: Record<string, unknown>;
}

export function PositionSizingBreakdown({ outputs }: PositionSizingBreakdownProps) {
  const units =
    typeof outputs.units === "number" ? outputs.units : null;
  const pctCapital =
    typeof outputs.pct_capital === "number" || typeof outputs.pct_capital === "string"
      ? Number(outputs.pct_capital)
      : null;
  const layersApplied = Array.isArray(outputs.layers_applied)
    ? (outputs.layers_applied as string[])
    : null;

  const hasData =
    units != null ||
    (pctCapital != null && !Number.isNaN(pctCapital)) ||
    (layersApplied != null && layersApplied.length > 0);

  if (!hasData) {
    return (
      <span className="text-xs text-muted-foreground">No sizing applied</span>
    );
  }

  return (
    <div className="flex flex-col gap-1.5">
      {units != null && (
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Units</span>
          <span className="text-xs font-medium tabular-nums text-foreground">
            {new Intl.NumberFormat("en-US").format(units)}
          </span>
        </div>
      )}
      {pctCapital != null && !Number.isNaN(pctCapital) && (
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">% Capital</span>
          <span className="text-xs font-medium tabular-nums text-foreground">
            {pctCapital.toFixed(2)}%
          </span>
        </div>
      )}
      {layersApplied != null && layersApplied.length > 0 && (
        <div className="flex flex-col gap-0.5">
          <span className="text-xs text-muted-foreground">Layers Applied</span>
          <div className="flex flex-wrap gap-1">
            {layersApplied.map((layer) => (
              <span
                key={layer}
                className="inline-flex items-center rounded-full border border-border bg-muted px-2 py-0.5 text-xs text-muted-foreground"
              >
                {layer}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
