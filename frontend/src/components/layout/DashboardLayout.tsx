import { Header } from "@/components/layout/Header";
import { ConnectionErrorBanner } from "@/components/layout/ConnectionStatus";
import { usePortfolio } from "@/api/hooks/usePortfolio";
import { useSignals } from "@/api/hooks/useSignals";
import { useDashboardStore } from "@/stores/dashboard";
import { PortfolioCard } from "@/components/portfolio/PortfolioCard";
import { RegimeIndicator } from "@/components/regime/RegimeIndicator";
import { SignalList } from "@/components/signals/SignalList";
import { ChartPanel } from "@/components/chart/ChartPanel";
import { MacroPanel } from "@/components/macro/MacroPanel";
import { LLMPanel } from "@/components/llm/LLMPanel";
import { SentimentContainer } from "@/components/sentiment/SentimentContainer";
import { PipelineFlow } from "@/components/pipeline/PipelineFlow";
import { PipelineTrigger } from "@/components/pipeline/PipelineTrigger";
import { StrategyList } from "@/components/strategies/StrategyList";
import { TrustWeights } from "@/components/strategies/TrustWeights";
import { BacktestPanel } from "@/components/backtest/BacktestPanel";

export function DashboardLayout() {
  const portfolio = usePortfolio();
  const signals = useSignals();

  const selectedSignalId = useDashboardStore((s) => s.selectedSignalId);
  const selectSignal = useDashboardStore((s) => s.selectSignal);

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-background text-foreground">
      <Header />
      <ConnectionErrorBanner />

      <main className="flex-1 overflow-auto p-3">
        <div className="mx-auto flex max-w-screen-2xl flex-col gap-3">
          {/* Row 1: Portfolio + Regime + Pipeline Trigger */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-12">
            <div className="lg:col-span-4">
              <PortfolioCard data={portfolio.data} isLoading={portfolio.isLoading} />
            </div>
            <div className="lg:col-span-4">
              <RegimeIndicator />
            </div>
            <div className="lg:col-span-4">
              <PipelineTrigger />
            </div>
          </div>

          {/* Row 2: Chart + Signals */}
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
            <div className="lg:col-span-8">
              <ChartPanel />
            </div>
            <div className="lg:col-span-4">
              <SignalList
                signals={signals.data}
                selectedSignalId={selectedSignalId}
                onSelectSignal={selectSignal}
              />
            </div>
          </div>

          {/* Row 3: Macro + LLM */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <MacroPanel />
            <LLMPanel />
          </div>

          {/* Row 4: Sentiment + Pipeline Flow */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <SentimentContainer />
            <PipelineFlow />
          </div>

          {/* Row 5: Strategies + Trust Weights */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <StrategyList />
            <TrustWeights />
          </div>

          {/* Row 6: Backtest */}
          <BacktestPanel />
        </div>
      </main>
    </div>
  );
}
