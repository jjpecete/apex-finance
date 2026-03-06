import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { MarketRegime } from "@/api/types";
import { POLLING } from "@/lib/utils";

export function useRegime() {
  const query = useQuery<MarketRegime>({
    queryKey: ["regime"],
    queryFn: () => get<MarketRegime>("/api/market/regime"),
    refetchInterval: POLLING.MEDIUM,
  });

  return {
    data: query.data,
    error: query.error,
    isLoading: query.isLoading,
  };
}
