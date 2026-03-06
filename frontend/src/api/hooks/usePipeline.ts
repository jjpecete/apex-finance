import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { PipelineCycleReport } from "@/api/types";

export function usePipeline() {
  const query = useQuery<PipelineCycleReport>({
    queryKey: ["pipeline"],
    queryFn: () => get<PipelineCycleReport>("/api/pipeline/last-cycle"),
    refetchInterval: false,
  });

  return {
    data: query.data,
    error: query.error,
    isLoading: query.isLoading,
    refetch: query.refetch,
  };
}
