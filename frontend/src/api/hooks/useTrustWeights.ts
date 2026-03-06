import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { TrustWeightsConfig } from "@/api/types";
import { POLLING } from "@/lib/utils";

interface TrustWeightsResponse {
  weights: Record<string, string>;
  adjustment_step: string;
  last_updated: string | null;
  source: string;
}

export function useTrustWeights() {
  const query = useQuery<TrustWeightsConfig>({
    queryKey: ["trustWeights"],
    queryFn: () =>
      get<TrustWeightsResponse>("/api/config/trust-weights").then((r) => ({
        technical: parseFloat(r.weights.technical ?? "0"),
        macro: parseFloat(r.weights.macro ?? "0"),
        cross_asset: parseFloat(r.weights.cross_asset ?? "0"),
        sentiment: parseFloat(r.weights.sentiment ?? "0"),
      })),
    refetchInterval: POLLING.SLOW,
  });

  return {
    data: query.data,
    error: query.error,
    isLoading: query.isLoading,
  };
}
