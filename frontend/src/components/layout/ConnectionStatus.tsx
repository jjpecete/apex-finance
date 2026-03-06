import { RefreshCw } from "lucide-react";
import { useHealth } from "@/api/hooks/useHealth";
import { cn } from "@/lib/utils";

export function ConnectionStatus() {
  const { isConnected, isLoading, error, refetch } = useHealth();

  return (
    <div className="flex flex-col items-end gap-1">
      <div className="flex items-center gap-2 text-sm">
        <span
          className={cn(
            "inline-block h-2 w-2 rounded-full",
            isLoading && "animate-pulse bg-warning",
            !isLoading && isConnected && "bg-success",
            !isLoading && !isConnected && "bg-destructive"
          )}
        />
        <span
          className={cn(
            "font-medium",
            isConnected
              ? "text-success"
              : "text-destructive"
          )}
        >
          {isLoading
            ? "Connecting..."
            : isConnected
              ? "Connected"
              : "Disconnected"}
        </span>

        {!isLoading && !isConnected && (
          <button
            type="button"
            onClick={() => void refetch()}
            className="ml-1 rounded p-1 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
            title="Retry connection"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        )}
      </div>

      {!isLoading && !isConnected && error && (
        <div className="rounded bg-destructive/10 px-2 py-1 text-xs text-destructive">
          {error.message}
        </div>
      )}
    </div>
  );
}

/**
 * Full-width error banner intended to sit at the top of the page.
 * Renders nothing when the API connection is healthy.
 */
export function ConnectionErrorBanner() {
  const { isConnected, isLoading, error, refetch } = useHealth();

  if (isLoading || isConnected) return null;

  return (
    <div className="flex items-center justify-between gap-3 border-b border-destructive/30 bg-destructive/10 px-4 py-2">
      <p className="text-xs font-medium text-destructive">
        API connection failed{error ? `: ${error.message}` : ""}
      </p>
      <button
        type="button"
        onClick={() => void refetch()}
        className={cn(
          "inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition-colors",
          "border border-destructive/30 text-destructive hover:bg-destructive/20",
        )}
      >
        <RefreshCw className="h-3 w-3" />
        Retry
      </button>
    </div>
  );
}
