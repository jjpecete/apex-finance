import { MessageSquare, AlertTriangle } from "lucide-react";
import type { SentimentSummary } from "@/api/types";
import { cn, formatDecimal, formatPercent, sentimentColor } from "@/lib/utils";

const DASH = "\u2014";

interface SentimentPanelProps {
  data: SentimentSummary | undefined;
  isLoading: boolean;
}

function PositionBar({
  longPct,
  shortPct,
}: {
  longPct: number;
  shortPct: number;
}) {
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between text-xs">
        <span className="text-long">Long {longPct.toFixed(1)}%</span>
        <span className="text-short">Short {shortPct.toFixed(1)}%</span>
      </div>
      <div className="flex h-2 w-full overflow-hidden rounded-full">
        <div
          className="bg-long/70 transition-all duration-300"
          style={{ width: `${longPct}%` }}
        />
        <div
          className="bg-short/70 transition-all duration-300"
          style={{ width: `${shortPct}%` }}
        />
      </div>
    </div>
  );
}

function CotPercentileBar({ pct52w }: { pct52w: number }) {
  const isExtreme = pct52w > 90 || pct52w < 10;
  const barColor = isExtreme ? "bg-warning" : "bg-primary";

  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between">
        <span className="text-xs text-muted-foreground">COT 52w Percentile</span>
        <span
          className={cn(
            "text-xs font-medium tabular-nums",
            isExtreme ? "text-warning" : "text-foreground",
          )}
        >
          {pct52w.toFixed(1)}%
        </span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
        <div
          className={cn("h-full rounded-full transition-all duration-300", barColor)}
          style={{ width: `${Math.min(Math.max(pct52w, 0), 100)}%` }}
        />
      </div>
    </div>
  );
}

export function SentimentPanel({ data, isLoading }: SentimentPanelProps) {
  const loading = isLoading || data == null;

  const longNum = loading ? 0 : Number(data.long_pct);
  const shortNum = loading ? 0 : Number(data.short_pct);
  const hasPositionData =
    !loading && !Number.isNaN(longNum) && !Number.isNaN(shortNum);

  const cotNet = loading ? null : data.cot_net_speculative;
  const cotPct = loading ? null : Number(data.cot_pct_52w);
  const hasCotPct = cotPct != null && !Number.isNaN(cotPct);
  const isExtremePositioning = hasCotPct && (cotPct > 90 || cotPct < 10);

  const sentimentLabel = loading ? null : data.news_sentiment_label;

  return (
    <div className="flex flex-col rounded-lg border border-border bg-card p-4">
      <div className="mb-3 flex items-center gap-2">
        <MessageSquare className="h-4 w-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">Sentiment</h2>
      </div>

      <div className="flex flex-col gap-3">
        {/* News sentiment */}
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">News Sentiment</span>
          <span
            className={cn(
              "text-sm font-medium",
              sentimentLabel != null
                ? sentimentColor(sentimentLabel)
                : "text-muted-foreground",
            )}
          >
            {loading
              ? DASH
              : sentimentLabel != null
                ? `${formatDecimal(data.news_sentiment, 3)} (${sentimentLabel})`
                : DASH}
          </span>
        </div>

        {/* Long / Short bar */}
        {hasPositionData ? (
          <PositionBar longPct={longNum} shortPct={shortNum} />
        ) : (
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted-foreground">Positioning</span>
            <span className="text-sm text-muted-foreground">{DASH}</span>
          </div>
        )}

        {/* COT net speculative */}
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">
            COT Net Speculative
          </span>
          <span className="text-sm font-medium tabular-nums text-foreground">
            {cotNet != null
              ? new Intl.NumberFormat("en-US").format(cotNet)
              : DASH}
          </span>
        </div>

        {/* COT 52w percentile bar */}
        {hasCotPct ? (
          <CotPercentileBar pct52w={cotPct} />
        ) : (
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted-foreground">
              COT 52w Percentile
            </span>
            <span className="text-sm text-muted-foreground">{DASH}</span>
          </div>
        )}

        {/* Extreme positioning warning */}
        {isExtremePositioning && (
          <div className="flex items-center gap-1.5 rounded-md border border-warning/30 bg-warning/10 px-2 py-1.5">
            <AlertTriangle className="h-3.5 w-3.5 text-warning" />
            <span className="text-xs font-medium text-warning">
              Extreme positioning ({formatPercent(data?.cot_pct_52w)} percentile)
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
