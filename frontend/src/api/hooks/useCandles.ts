import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { Candle } from "@/api/types";
import { POLLING } from "@/lib/utils";
import { useDashboardStore } from "@/stores/dashboard";

interface CandleListResponse {
  pair: string;
  timeframe: string;
  data: Candle[];
}

export function useCandles() {
  const timeframe = useDashboardStore((s) => s.selectedTimeframe);

  const query = useQuery<Candle[]>({
    queryKey: ["candles", timeframe],
    queryFn: () =>
      get<CandleListResponse>("/api/market/candles", {
        params: { timeframe },
      }).then((r) =>
        (r.data ?? []).map((c) => ({
          ...c,
          open: Number(c.open),
          high: Number(c.high),
          low: Number(c.low),
          close: Number(c.close),
          volume: c.volume != null ? Number(c.volume) : null,
        })),
      ),
    refetchInterval: POLLING.MEDIUM,
  });

  return {
    data: query.data ?? [],
    error: query.error,
    isLoading: query.isLoading,
  };
}
