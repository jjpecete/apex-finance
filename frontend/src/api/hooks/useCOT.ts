import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { COTReport } from "@/api/types";
import { POLLING } from "@/lib/utils";

export function useCOT() {
  const query = useQuery<COTReport>({
    queryKey: ["cot"],
    queryFn: () => get<COTReport>("/api/macro/cot"),
    refetchInterval: POLLING.SLOW,
  });

  return {
    data: query.data,
    error: query.error,
    isLoading: query.isLoading,
  };
}
