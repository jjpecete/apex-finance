import { Brain } from "lucide-react";
import { useLLM } from "@/api/hooks/useLLM";
import { cn } from "@/lib/utils";
import { CBClassification } from "@/components/llm/CBClassification";
import { FinBERTBreakdown } from "@/components/llm/FinBERTBreakdown";
import { SelfConsistency } from "@/components/llm/SelfConsistency";
import { ConfidenceModulation } from "@/components/llm/ConfidenceModulation";

export function LLMPanel() {
  const { data, isLoading } = useLLM();

  const noData = !isLoading && (data == null || data.timestamp == null);

  return (
    <div className="flex flex-col gap-3">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Brain className="h-4 w-4 text-primary" />
          <h2 className="text-sm font-semibold text-foreground">
            LLM Intelligence
          </h2>
        </div>

        {/* Models loaded badges */}
        {data != null && data.models_loaded.length > 0 && (
          <div className="flex flex-wrap items-center gap-1">
            {data.models_loaded.map((model) => (
              <span
                key={model}
                className={cn(
                  "rounded bg-muted px-2 py-0.5 text-[10px] font-medium text-muted-foreground",
                )}
              >
                {model}
              </span>
            ))}
          </div>
        )}
      </div>

      {isLoading && (
        <p className="py-4 text-center text-xs text-muted-foreground">
          Loading LLM data...
        </p>
      )}

      {noData && (
        <div className="rounded-lg border border-border bg-card p-6 text-center">
          <p className="text-sm text-muted-foreground">
            LLM analysis runs when the pipeline generates signal candidates.
            Trigger a pipeline run when market conditions align with active
            strategies.
          </p>
        </div>
      )}

      {!isLoading && data != null && data.timestamp != null && (
        <>
          <CBClassification data={data.cb_classification} />
          <FinBERTBreakdown
            details={data.sentiment_details}
            aggregate={data.sentiment_aggregate}
          />
          <SelfConsistency data={data.self_consistency} />
          <ConfidenceModulation data={data.confidence_modulation} />
        </>
      )}
    </div>
  );
}
