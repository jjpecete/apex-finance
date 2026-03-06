import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, X, Loader2 } from "lucide-react";
import { post } from "@/api/client";
import { cn, statusColor } from "@/lib/utils";

interface SignalActionsProps {
  signalId: string;
  status: string;
  onAction: () => void;
}

export function SignalActions({ signalId, status, onAction }: SignalActionsProps) {
  const queryClient = useQueryClient();

  const approveMutation = useMutation<unknown, Error>({
    mutationFn: () => post(`/api/signals/${signalId}/approve`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["signals"] });
      onAction();
    },
  });

  const rejectMutation = useMutation<unknown, Error>({
    mutationFn: () => post(`/api/signals/${signalId}/reject`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["signals"] });
      onAction();
    },
  });

  const isPending = approveMutation.isPending || rejectMutation.isPending;

  // If not "generated", show status badge only
  if (status !== "generated") {
    return (
      <span
        className={cn(
          "inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-semibold capitalize",
          status === "approved"
            ? "border-success/30 bg-success/15 text-success"
            : status === "rejected"
              ? "border-destructive/30 bg-destructive/15 text-destructive"
              : cn("border-border bg-muted", statusColor(status)),
        )}
      >
        {status}
      </span>
    );
  }

  return (
    <div className="flex items-center gap-1.5">
      {/* Approve button */}
      <button
        type="button"
        disabled={isPending}
        onClick={() => approveMutation.mutate()}
        className={cn(
          "inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium transition-colors",
          "border border-success/30 bg-success/15 text-success",
          "hover:bg-success/25",
          "disabled:pointer-events-none disabled:opacity-50",
        )}
      >
        {approveMutation.isPending ? (
          <Loader2 className="h-3 w-3 animate-spin" />
        ) : (
          <Check className="h-3 w-3" />
        )}
        Approve
      </button>

      {/* Reject button */}
      <button
        type="button"
        disabled={isPending}
        onClick={() => rejectMutation.mutate()}
        className={cn(
          "inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium transition-colors",
          "border border-destructive/30 bg-destructive/15 text-destructive",
          "hover:bg-destructive/25",
          "disabled:pointer-events-none disabled:opacity-50",
        )}
      >
        {rejectMutation.isPending ? (
          <Loader2 className="h-3 w-3 animate-spin" />
        ) : (
          <X className="h-3 w-3" />
        )}
        Reject
      </button>
    </div>
  );
}
