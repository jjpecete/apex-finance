import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { NewsArticle } from "@/api/types";
import { POLLING } from "@/lib/utils";

interface NewsListResponse {
  data: NewsArticle[];
  pagination: { offset: number; limit: number; total: number };
}

export function useNews() {
  const query = useQuery<NewsArticle[]>({
    queryKey: ["news"],
    queryFn: () =>
      get<NewsListResponse>("/api/macro/news").then((r) => r.data),
    refetchInterval: POLLING.SLOW,
  });

  return {
    data: query.data ?? [],
    error: query.error,
    isLoading: query.isLoading,
  };
}
