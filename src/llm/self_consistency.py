"""Self-consistency classification - 3 runs with agreement check."""
from __future__ import annotations

from collections import Counter
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)

class SelfConsistencyChecker:
    """Run classification N times and check agreement.

    Uses 3 runs with temperature=0.3. Requires >=60% agreement (2 of 3).
    If agreement fails, return confidence=0.0.
    """

    def __init__(self, n_runs: int = 3, temperature: float = 0.3,
                 min_agreement: float = 0.60):
        self.n_runs = n_runs
        self.temperature = temperature
        self.min_agreement = min_agreement

    def check(self, classifier, text: str) -> dict:
        """Run classifier n_runs times and check agreement.

        Returns: {label, score, confidence, agreement, runs: [...]}
        """
        runs = []
        labels = []
        scores = []

        for _i in range(self.n_runs):
            result = classifier.classify(text)
            runs.append(result)
            labels.append(result["label"])
            scores.append(result["score"])

        # Check agreement
        label_counts = Counter(labels)
        majority_label, majority_count = label_counts.most_common(1)[0]
        agreement = majority_count / self.n_runs

        if agreement >= self.min_agreement:
            # Use majority label and average score of majority runs
            majority_scores = [s for lbl, s in zip(labels, scores, strict=False) if lbl == majority_label]
            avg_score = sum(majority_scores) / len(majority_scores)
            confidence = Decimal(str(agreement))

            logger.info("self_consistency_pass",
                       label=majority_label, agreement=agreement,
                       n_runs=self.n_runs)
        else:
            # Agreement failed - discard
            majority_label = "neutral"
            avg_score = Decimal("0")
            confidence = Decimal("0")

            logger.warning("self_consistency_fail",
                          agreement=agreement, labels=labels,
                          min_required=self.min_agreement)

        return {
            "label": majority_label,
            "score": avg_score,
            "confidence": confidence,
            "agreement": agreement,
            "runs": runs,
        }
