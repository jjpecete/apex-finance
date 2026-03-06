"""FOMC-RoBERTa wrapper for CB statement classification."""
from __future__ import annotations

from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)

class CBClassifier:
    """Classifies central bank communications as hawkish/dovish/neutral.

    Uses gtfintechlab/FOMC-RoBERTa model. Per-sentence classification
    with confidence-weighted aggregation.
    """

    def __init__(self, model_name: str = "gtfintechlab/FOMC-RoBERTa"):
        self.model_name = model_name
        self._pipeline = None  # Lazy loading

    def _load_model(self) -> None:
        """Load model on first use (lazy initialization)."""
        if self._pipeline is None:
            from transformers import pipeline
            logger.info("loading_cb_model", model=self.model_name)
            self._pipeline = pipeline("text-classification", model=self.model_name)
            logger.info("cb_model_loaded")

    def classify(self, text: str) -> dict:
        """Classify CB statement text.

        Split into sentences, classify each, aggregate with confidence weighting.
        Returns: {label, score (-1 to 1), confidence, sentences: [...]}
        """
        self._load_model()

        sentences = self._split_sentences(text)
        if not sentences:
            return {"label": "neutral", "score": Decimal("0"),
                    "confidence": Decimal("0"), "sentences": []}

        results = []
        hawk_score = Decimal("0")
        dove_score = Decimal("0")
        total_confidence = Decimal("0")

        for sentence in sentences:
            result = self._pipeline(sentence, truncation=True, max_length=512)
            if result:
                label = result[0]["label"].lower()
                conf = Decimal(str(result[0]["score"]))

                if "hawkish" in label:
                    hawk_score += conf
                elif "dovish" in label:
                    dove_score += conf

                total_confidence += conf
                results.append({"sentence": sentence, "label": label, "confidence": float(conf)})

        # Net score: -1 (dovish) to +1 (hawkish)
        if total_confidence > 0:
            net_score = (hawk_score - dove_score) / total_confidence
        else:
            net_score = Decimal("0")

        # Label thresholds
        if net_score > Decimal("0.1"):
            label = "hawkish"
        elif net_score < Decimal("-0.1"):
            label = "dovish"
        else:
            label = "neutral"

        confidence = total_confidence / len(sentences) if sentences else Decimal("0")

        logger.info("cb_classified", label=label, score=float(net_score),
                   confidence=float(confidence), n_sentences=len(sentences))

        return {
            "label": label,
            "score": net_score,
            "confidence": confidence,
            "sentences": results,
        }

    def compute_tone_delta(self, current_score: Decimal, previous_score: Decimal | None) -> Decimal | None:
        """Compute tone shift vs previous meeting. Signal is the CHANGE."""
        if previous_score is None:
            return None
        return current_score - previous_score

    def _split_sentences(self, text: str) -> list[str]:
        """Split text into sentences for per-sentence classification."""
        import re
        sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        return [s.strip() for s in sentences if len(s.strip()) > 10]
