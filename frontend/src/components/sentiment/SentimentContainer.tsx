import { useSentiment } from "@/api/hooks/useSentiment";
import { useCOT } from "@/api/hooks/useCOT";
import { SentimentPanel } from "@/components/sentiment/SentimentPanel";
import { COTGauge } from "@/components/sentiment/COTGauge";
import { CrossAssetGrid } from "@/components/sentiment/CrossAssetGrid";

export function SentimentContainer() {
  const sentiment = useSentiment();
  const cot = useCOT();

  return (
    <div className="flex flex-col gap-4">
      <SentimentPanel data={sentiment.data} isLoading={sentiment.isLoading} />
      <COTGauge report={cot.data} />
      <CrossAssetGrid />
    </div>
  );
}
