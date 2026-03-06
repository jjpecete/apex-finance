import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Play, Loader2, CheckCircle, XCircle } from "lucide-react";
import { post } from "@/api/client";
import { cn } from "@/lib/utils";

interface TriggerResponse {
  signals_generated: number;
  duration_seconds: number;
}

export function PipelineTrigger() {
  const queryClient = useQueryClient();
  const [result, setResult] = useState<TriggerResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const mutation = useMutation<TriggerResponse, Error>({
    mutationFn: () => post<TriggerResponse>("/api/pipeline/trigger"),
    onSuccess: (data) => {
      setResult(data);
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["pipeline"] });
      void queryClient.invalidateQueries({ queryKey: ["signals"] });

      // Clear success message after 5 seconds
      setTimeout(() => setResult(null), 5_000);
    },
    onError: (error) => {
      setErrorMsg(error.message);
      setResult(null);

      // Clear error message after 8 seconds
      setTimeout(() => setErrorMsg(null), 8_000);
    },
  });

  return (
    <div className="flex flex-col gap-2">
      <button
        type="button"
        disabled={mutation.isPending}
        onClick={() => mutation.mutate()}
        className={cn(
          "inline-flex items-center justify-center gap-2 rounded-md px-4 py-2 text-sm font-medium transition-colors",
          "border border-primary bg-primary text-primary-foreground",
          "hover:bg-primary/90",
          "disabled:pointer-events-none disabled:opacity-50",
        )}
      >
        {mutation.isPending ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Running...
          </>
        ) : (
          <>
            <Play className="h-4 w-4" />
            Run Pipeline
          </>
        )}
      </button>

      {/* Success feedback */}
      {result != null && (
        <div className="flex items-center gap-1.5 rounded-md border border-success/30 bg-success/10 px-2 py-1.5">
          <CheckCircle className="h-3.5 w-3.5 text-success" />
          <span className="text-xs text-success">
            {result.signals_generated} signal(s) generated in{" "}
            {result.duration_seconds.toFixed(2)}s
          </span>
        </div>
      )}

      {/* Error feedback */}
      {errorMsg != null && (
        <div className="flex items-center gap-1.5 rounded-md border border-destructive/30 bg-destructive/10 px-2 py-1.5">
          <XCircle className="h-3.5 w-3.5 text-destructive" />
          <span className="text-xs text-destructive">{errorMsg}</span>
        </div>
      )}
    </div>
  );
}
