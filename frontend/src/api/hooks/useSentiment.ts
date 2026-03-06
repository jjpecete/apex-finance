import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { SentimentSummary } from "@/api/types";
import { POLLING } from "@/lib/utils";

export function useSentiment() {
  const query = useQuery<SentimentSummary>({
    queryKey: ["sentiment"],
    queryFn: () => get<SentimentSummary>("/api/macro/sentiment"),
    refetchInterval: POLLING.SLOW,
  });

  return {
    data: query.data,
    error: query.error,
    isLoading: query.isLoading,
  };
}
