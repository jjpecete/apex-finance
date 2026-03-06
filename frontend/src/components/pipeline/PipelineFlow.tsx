import { Workflow } from "lucide-react";
import { usePipeline } from "@/api/hooks/usePipeline";
import { formatTime, formatDate } from "@/lib/utils";
import { PipelineStage } from "@/components/pipeline/PipelineStage";

export function PipelineFlow() {
  const { data, isLoading } = usePipeline();

  const hasData = data != null && data.stages.length > 0;

  return (
    <div className="flex flex-col rounded-lg border border-border bg-card p-4">
      <div className="mb-3 flex items-center gap-2">
        <Workflow className="h-4 w-4 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">Pipeline Flow</h2>
      </div>

      {isLoading && (
        <p className="text-sm text-muted-foreground">Loading...</p>
      )}

      {!isLoading && !hasData && (
        <p className="text-sm text-muted-foreground">
          No pipeline cycle run yet
        </p>
      )}

      {!isLoading && hasData && (
        <>
          {/* Summary row */}
          <div className="mb-3 flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
            {data.timestamp != null && (
              <span>
                {formatDate(data.timestamp)} {formatTime(data.timestamp)}
              </span>
            )}
            {data.duration_seconds != null && (
              <span>
                Duration: {data.duration_seconds.toFixed(2)}s
              </span>
            )}
            <span>
              Signals: {data.signals_generated}
            </span>
          </div>

          {/* Stages with connecting line */}
          <div className="relative flex flex-col gap-2">
            {/* Vertical connecting line */}
            {data.stages.length > 1 && (
              <div className="absolute left-4 top-4 bottom-4 w-px bg-border" />
            )}
            {data.stages.map((stage) => (
              <div key={stage.name} className="relative z-10">
                {/* Connector dot */}
                {data.stages.length > 1 && (
                  <div className="absolute left-[13px] top-3.5 h-2 w-2 rounded-full border border-border bg-card" />
                )}
                <div className={data.stages.length > 1 ? "pl-8" : ""}>
                  <PipelineStage stage={stage} />
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
