import { Globe } from "lucide-react";
import { useCrossAsset } from "@/api/hooks/useCrossAsset";
import { cn, formatDecimal, formatPercent } from "@/lib/utils";

const DASH = "\u2014";

interface AssetCellProps {
  label: string;
  value: string;
  vrpZScore?: string | null;
  isPercent?: boolean;
}

function AssetCell({ label, value, vrpZScore, isPercent }: AssetCellProps) {
  return (
    <div className="flex flex-col gap-0.5 rounded-md border border-border bg-card/50 p-2">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className="text-sm font-medium tabular-nums text-foreground">
        {value}
      </span>
      {vrpZScore != null && vrpZScore !== "" && (
        <span
          className={cn(
            "text-xs tabular-nums",
            Number(vrpZScore) > 1
              ? "text-destructive"
              : Number(vrpZScore) < -1
                ? "text-success"
                : "text-muted-foreground",
          )}
        >
          VRP z: {formatDecimal(vrpZScore, 2)}
        </span>
      )}
      {isPercent && (
        <span className="text-[10px] text-muted-foreground">MTD</span>
      )}
    </div>
  );
}

export function CrossAssetGrid() {
  const { data, isLoading } = useCrossAsset();
  const loading = isLoading || data == null;

  return (
    <div className="flex flex-col rounded-lg border border-border bg-card p-4">
      <div className="mb-3 flex items-center gap-2">
        <Globe className="h-4 w-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">Cross-Asset</h2>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        <AssetCell
          label="DXY"
          value={loading ? DASH : formatDecimal(data.dxy, 2)}
          vrpZScore={loading ? null : data.vrp_zscore}
        />
        <AssetCell
          label="US 10Y"
          value={loading ? DASH : formatDecimal(data.us10y, 3)}
        />
        <AssetCell
          label="DE 10Y"
          value={loading ? DASH : formatDecimal(data.de10y, 3)}
        />
        <AssetCell
          label="XAU/USD"
          value={loading ? DASH : formatDecimal(data.xau_usd, 2)}
        />
        <AssetCell
          label="S&P 500 MTD"
          value={loading ? DASH : formatPercent(data.sp500_return_mtd)}
          isPercent
        />
        <AssetCell
          label="STOXX 600 MTD"
          value={loading ? DASH : formatPercent(data.stoxx600_return_mtd)}
          isPercent
        />
      </div>
    </div>
  );
}
