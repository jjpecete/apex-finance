import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { StrategyConfig } from "@/api/types";
import { POLLING } from "@/lib/utils";

interface StrategiesListResponse {
  strategies: StrategyConfig[];
}

export function useStrategies() {
  const query = useQuery<StrategyConfig[]>({
    queryKey: ["strategies"],
    queryFn: () =>
      get<StrategiesListResponse>("/api/config/strategies").then(
        (r) => r.strategies,
      ),
    refetchInterval: POLLING.SLOW,
  });

  return {
    data: query.data ?? [],
    error: query.error,
    isLoading: query.isLoading,
  };
}
