import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { TechnicalIndicators } from "@/api/types";
import { POLLING } from "@/lib/utils";

interface IndicatorSetResponse {
  pair: string;
  timeframe: string;
  timestamp: string | null;
  indicators: TechnicalIndicators;
}

export function useIndicators() {
  const query = useQuery<TechnicalIndicators | undefined>({
    queryKey: ["indicators"],
    queryFn: () =>
      get<IndicatorSetResponse>("/api/market/indicators").then(
        (r) => r.indicators,
      ),
    refetchInterval: POLLING.MEDIUM,
  });

  return {
    data: query.data,
    error: query.error,
    isLoading: query.isLoading,
  };
}
