import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { HealthStatus } from "@/api/types";
import { POLLING } from "@/lib/utils";

export function useHealth() {
  const query = useQuery<HealthStatus>({
    queryKey: ["health"],
    queryFn: () => get<HealthStatus>("/api/health"),
    refetchInterval: POLLING.MEDIUM,
  });

  const isConnected =
    query.isSuccess && query.data?.status === "healthy";

  return {
    isConnected,
    data: query.data ?? null,
    error: query.error,
    isLoading: query.isLoading,
    refetch: query.refetch,
  };
}
