import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { PortfolioSnapshot } from "@/api/types";
import { POLLING } from "@/lib/utils";

export function usePortfolio() {
  const query = useQuery<PortfolioSnapshot>({
    queryKey: ["portfolio"],
    queryFn: () => get<PortfolioSnapshot>("/api/portfolio/status"),
    refetchInterval: POLLING.FAST,
  });

  return {
    data: query.data,
    error: query.error,
    isLoading: query.isLoading,
  };
}
