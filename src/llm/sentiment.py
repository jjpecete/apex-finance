"""FinBERT wrapper for financial news sentiment analysis."""
from __future__ import annotations

from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)

class SentimentAnalyzer:
    """FinBERT-based sentiment analyzer for financial news headlines."""

    def __init__(self, model_name: str = "ProsusAI/finbert"):
        self.model_name = model_name
        self._pipeline = None

    def _load_model(self) -> None:
        if self._pipeline is None:
            from transformers import pipeline
            logger.info("loading_sentiment_model", model=self.model_name)
            self._pipeline = pipeline("sentiment-analysis", model=self.model_name)
            logger.info("sentiment_model_loaded")

    def analyze(self, headlines: list[str]) -> list[dict]:
        """Analyze sentiment of multiple headlines.

        Returns list of {headline, score (-1 to 1), label (positive/negative/neutral)}.
        """
        self._load_model()
        results = []

        for headline in headlines:
            try:
                output = self._pipeline(headline, truncation=True, max_length=512)
                if output:
                    label = output[0]["label"].lower()
                    raw_score = Decimal(str(output[0]["score"]))

                    # Convert to -1 to +1 scale
                    if label == "positive":
                        score = raw_score
                    elif label == "negative":
                        score = -raw_score
                    else:
                        score = Decimal("0")

                    results.append({"headline": headline, "score": score, "label": label})
            except Exception as e:
                logger.warning("sentiment_error", headline=headline[:50], error=str(e))
                results.append({"headline": headline, "score": Decimal("0"), "label": "neutral"})

        return results

    def aggregate_sentiment(self, results: list[dict]) -> Decimal:
        """Calculate average sentiment score across all analyzed headlines."""
        if not results:
            return Decimal("0")
        scores = [r["score"] for r in results]
        return sum(scores) / len(scores)
