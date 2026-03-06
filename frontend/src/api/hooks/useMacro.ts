import { useQuery } from "@tanstack/react-query";
import { get } from "@/api/client";
import type { MacroContext } from "@/api/types";
import { POLLING } from "@/lib/utils";

export function useMacro() {
  const query = useQuery<MacroContext>({
    queryKey: ["macro"],
    queryFn: () => get<MacroContext>("/api/macro/context"),
    refetchInterval: POLLING.SLOW,
  });

  return {
    data: query.data,
    error: query.error,
    isLoading: query.isLoading,
  };
}
