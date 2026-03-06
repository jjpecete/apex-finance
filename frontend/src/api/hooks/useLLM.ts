import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { LLMPipelineStatus } from "@/api/types";

export function useLLM() {
  const query = useQuery<LLMPipelineStatus>({
    queryKey: ["llm"],
    queryFn: () => get<LLMPipelineStatus>("/api/llm/status"),
    enabled: true,
    refetchInterval: false,
  });

  return {
    data: query.data,
    error: query.error,
    isLoading: query.isLoading,
    refetch: query.refetch,
  };
}
