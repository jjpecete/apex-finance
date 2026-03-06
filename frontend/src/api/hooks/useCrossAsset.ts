import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { CrossAssetData } from "@/api/types";
import { POLLING } from "@/lib/utils";

export function useCrossAsset() {
  const query = useQuery<CrossAssetData>({
    queryKey: ["crossAsset"],
    queryFn: () => get<CrossAssetData>("/api/cross-asset"),
    refetchInterval: POLLING.SLOW,
  });

  return {
    data: query.data,
    error: query.error,
    isLoading: query.isLoading,
  };
}
