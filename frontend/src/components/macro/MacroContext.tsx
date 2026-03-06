import { Globe } from "lucide-react";
import { useMacro } from "@/api/hooks/useMacro";
import { cn, formatDecimal, formatPercent } from "@/lib/utils";

const DASH = "\u2014";

interface MacroMetricProps {
  label: string;
  value: string;
  highlighted?: boolean;
}

function MacroMetric({ label, value, highlighted }: MacroMetricProps) {
  return (
    <div
      className={cn(
        "flex flex-col gap-0.5 rounded p-2",
        highlighted ? "bg-primary/10" : "bg-muted/30",
      )}
    >
      <span className="text-[10px] uppercase tracking-wider text-muted-foreground">
        {label}
      </span>
      <span
        className={cn(
          "text-sm font-semibold tabular-nums",
          highlighted ? "text-primary" : "text-foreground",
        )}
      >
        {value}
      </span>
    </div>
  );
}

export function MacroContext() {
  const { data, isLoading } = useMacro();
  const loading = isLoading || data == null;

  return (
    <div className="flex flex-col rounded-lg border border-border bg-card p-4">
      <div className="mb-3 flex items-center gap-2">
        <Globe className="h-4 w-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">Macro Context</h2>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
        <MacroMetric
          label="Fed Funds Rate"
          value={loading ? DASH : formatPercent(data.fed_funds_rate)}
        />
        <MacroMetric
          label="ECB Deposit Rate"
          value={loading ? DASH : formatPercent(data.ecb_deposit_rate)}
        />
        <MacroMetric
          label="Rate Differential"
          value={loading ? DASH : formatDecimal(data.rate_differential)}
          highlighted
        />
        <MacroMetric
          label="US CPI YoY"
          value={loading ? DASH : formatPercent(data.us_cpi_yoy)}
        />
        <MacroMetric
          label="EU CPI YoY"
          value={loading ? DASH : formatPercent(data.eu_cpi_yoy)}
        />
        <MacroMetric
          label="US GDP QoQ"
          value={loading ? DASH : formatPercent(data.us_gdp_qoq)}
        />
        <MacroMetric
          label="EU GDP QoQ"
          value={loading ? DASH : formatPercent(data.eu_gdp_qoq)}
        />
      </div>
    </div>
  );
}
