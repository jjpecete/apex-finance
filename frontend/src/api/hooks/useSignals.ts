import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { Signal } from "@/api/types";
import { POLLING } from "@/lib/utils";

interface SignalListResponse {
  data: Signal[];
  pagination: { offset: number; limit: number; total: number };
}

export function useSignals() {
  const query = useQuery<Signal[]>({
    queryKey: ["signals"],
    queryFn: () =>
      get<SignalListResponse>("/api/signals").then((r) => r.data),
    refetchInterval: POLLING.FAST,
  });

  return {
    data: query.data ?? [],
    error: query.error,
    isLoading: query.isLoading,
  };
}
