import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { post } from "@/api/client";
import type { BacktestResponse } from "@/api/types";

interface BacktestRequestBody {
  strategy_id?: string;
  strategies?: string[];
  timeframe?: string;
}

export function useBacktest() {
  const [data, setData] = useState<BacktestResponse | null>(null);

  const mutation = useMutation<BacktestResponse, Error, BacktestRequestBody>({
    mutationFn: (body) =>
      post<BacktestResponse>("/api/backtest/run", body),
    onSuccess: (response) => {
      setData(response);
    },
  });

  function trigger(strategyId?: string) {
    const body: BacktestRequestBody = {};
    if (strategyId && strategyId !== "ALL") {
      body.strategy_id = strategyId;
    }
    mutation.mutate(body);
  }

  return {
    trigger,
    data,
    isRunning: mutation.isPending,
    error: mutation.error,
  };
}
