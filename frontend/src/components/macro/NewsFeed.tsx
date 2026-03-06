import { Newspaper } from "lucide-react";
import { useNews } from "@/api/hooks/useNews";
import { cn, formatTime, sentimentColor } from "@/lib/utils";

function sentimentLabel(score: string | null): string {
  if (score == null) return "neutral";
  const num = Number(score);
  if (Number.isNaN(num)) return "neutral";
  if (num > 0.1) return "positive";
  if (num < -0.1) return "negative";
  return "neutral";
}

function sentimentBarWidth(score: string | null): string {
  if (score == null) return "50%";
  const num = Number(score);
  if (Number.isNaN(num)) return "50%";
  // Map -1..+1 to 0..100%
  const pct = ((num + 1) / 2) * 100;
  return `${Math.max(0, Math.min(100, pct)).toFixed(0)}%`;
}

function sentimentBarColor(label: string): string {
  switch (label) {
    case "positive":
      return "bg-success";
    case "negative":
      return "bg-destructive";
    case "neutral":
    default:
      return "bg-muted-foreground";
  }
}

export function NewsFeed() {
  const { data: articles, isLoading } = useNews();

  return (
    <div className="flex flex-col rounded-lg border border-border bg-card p-4">
      <div className="mb-3 flex items-center gap-2">
        <Newspaper className="h-4 w-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">News</h2>
      </div>

      <div className="max-h-72 space-y-2 overflow-auto">
        {isLoading && (
          <p className="py-4 text-center text-xs text-muted-foreground">
            Loading news...
          </p>
        )}

        {!isLoading && articles.length === 0 && (
          <p className="py-4 text-center text-xs text-muted-foreground">
            No news articles
          </p>
        )}

        {articles.map((article, idx) => {
          const label = sentimentLabel(article.sentiment_score);
          return (
            <div
              key={`${article.published_at}-${idx}`}
              className="flex flex-col gap-1 rounded border border-border/50 px-3 py-2"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="text-xs font-semibold leading-tight text-foreground">
                  {article.headline}
                </span>
                <span className="shrink-0 text-[10px] tabular-nums text-muted-foreground">
                  {formatTime(article.published_at)}
                </span>
              </div>

              <div className="flex items-center justify-between gap-2">
                <span className="text-[10px] text-muted-foreground">
                  {article.source ?? "Unknown source"}
                </span>

                <div className="flex items-center gap-1.5">
                  {/* Sentiment bar */}
                  <div className="h-1.5 w-16 overflow-hidden rounded-full bg-muted">
                    <div
                      className={cn("h-full rounded-full transition-all", sentimentBarColor(label))}
                      style={{ width: sentimentBarWidth(article.sentiment_score) }}
                    />
                  </div>
                  <span
                    className={cn(
                      "text-[10px] font-medium",
                      sentimentColor(label),
                    )}
                  >
                    {label}
                  </span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
