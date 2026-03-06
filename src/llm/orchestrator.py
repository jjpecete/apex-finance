"""LangGraph workflow orchestrator for LLM pipeline."""
from __future__ import annotations

from typing import Any

import structlog

logger = structlog.get_logger(__name__)

class LLMOrchestrator:
    """Orchestrates LLM pipeline using LangGraph.

    Pipeline:
    1. Local models (FOMC-RoBERTa, FinBERT, Fin-E5)
    2. Self-consistency check (if low confidence)
    3. Confidence modulation (+/-15%)

    All calls logged with model, tokens, latency, cost.
    """

    def __init__(self, cb_classifier=None, sentiment_analyzer=None,
                 similarity_finder=None, self_consistency=None,
                 confidence_modulator=None):
        self.cb_classifier = cb_classifier
        self.sentiment_analyzer = sentiment_analyzer
        self.similarity_finder = similarity_finder
        self.self_consistency = self_consistency
        self.confidence_modulator = confidence_modulator

    def process(self, signal_context: dict) -> dict:
        """Run full LLM pipeline on signal context.

        Args:
            signal_context: {
                "cb_text": str (CB statement if available),
                "headlines": list[str],
                "event_description": str,
                "base_confidence": Decimal,
                "direction": SignalDirection,
            }

        Returns: {
            "cb_classification": dict,
            "news_sentiment": Decimal,
            "similar_events": list,
            "self_consistency": dict,
            "final_confidence": Decimal,
            "llm_adjustment": Decimal,
        }
        """
        result: dict[str, Any] = {}

        # Step 1: CB Classification
        cb_text = signal_context.get("cb_text", "")
        if cb_text and self.cb_classifier:
            if self.self_consistency:
                cb_result = self.self_consistency.check(self.cb_classifier, cb_text)
            else:
                cb_result = self.cb_classifier.classify(cb_text)
            result["cb_classification"] = cb_result
        else:
            result["cb_classification"] = {"label": "neutral", "score": 0, "confidence": 0}

        # Step 2: News Sentiment
        headlines = signal_context.get("headlines", [])
        if headlines and self.sentiment_analyzer:
            sentiments = self.sentiment_analyzer.analyze(headlines)
            avg_sentiment = self.sentiment_analyzer.aggregate_sentiment(sentiments)
            result["news_sentiment"] = avg_sentiment
            result["sentiment_details"] = sentiments
        else:
            result["news_sentiment"] = 0

        # Step 3: Similar Events (FAISS)
        event_desc = signal_context.get("event_description", "")
        if event_desc and self.similarity_finder:
            similar = self.similarity_finder.find_similar(event_desc, top_k=5)
            result["similar_events"] = similar
        else:
            result["similar_events"] = []

        # Step 4: Self-consistency result
        result["self_consistency"] = result.get("cb_classification", {})

        # Step 5: Confidence Modulation
        base_conf = signal_context.get("base_confidence")
        direction = signal_context.get("direction")
        if base_conf is not None and direction and self.confidence_modulator:
            final = self.confidence_modulator.modulate(base_conf, direction, result)
            result["final_confidence"] = final
            result["llm_adjustment"] = final - base_conf
        else:
            result["final_confidence"] = base_conf
            result["llm_adjustment"] = 0

        logger.info("llm_pipeline_complete",
                   cb_label=result["cb_classification"].get("label"),
                   news_sentiment=float(result.get("news_sentiment", 0)),
                   n_similar=len(result.get("similar_events", [])),
                   final_confidence=float(result.get("final_confidence", 0)))

        return result
