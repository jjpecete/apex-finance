import { Scale } from "lucide-react";
import { useTrustWeights } from "@/api/hooks/useTrustWeights";
import { cn } from "@/lib/utils";

const DASH = "\u2014";

interface WeightBarProps {
  label: string;
  value: number | undefined;
}

function WeightBar({ label, value }: WeightBarProps) {
  const pct = value != null ? Math.min(Math.max(value * 100, 0), 100) : 0;
  const hasValue = value != null;

  return (
    <div className="flex flex-col gap-0.5">
      <div className="flex items-center justify-between">
        <span className="text-xs text-muted-foreground">{label}</span>
        <span className="text-xs font-medium tabular-nums text-foreground">
          {hasValue ? `${pct.toFixed(0)}%` : DASH}
        </span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
        <div
          className={cn(
            "h-full rounded-full bg-primary transition-all duration-300",
          )}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

type WeightKey = "technical" | "macro" | "cross_asset" | "sentiment";

const WEIGHT_LABELS: { key: WeightKey; label: string }[] = [
  { key: "technical", label: "Technical" },
  { key: "macro", label: "Macro" },
  { key: "cross_asset", label: "Cross-Asset" },
  { key: "sentiment", label: "Sentiment" },
];

export function TrustWeights() {
  const { data, isLoading } = useTrustWeights();
  const loading = isLoading || data == null;

  return (
    <div className="flex flex-col rounded-lg border border-border bg-card p-4">
      <div className="mb-3 flex items-center gap-2">
        <Scale className="h-4 w-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">Trust Weights</h2>
      </div>

      <div className="flex flex-col gap-3">
        {WEIGHT_LABELS.map(({ key, label }) => (
          <WeightBar
            key={key}
            label={label}
            value={loading ? undefined : data[key]}
          />
        ))}
      </div>
    </div>
  );
}
