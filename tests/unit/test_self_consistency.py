"""Tests for SelfConsistencyChecker - multi-run agreement (T067).

Covers:
  - Full agreement: 3/3 agree -> agreement = 1.0, use label.
  - Majority agreement: 2/3 agree -> agreement = 0.67, use majority.
  - No agreement: 3 different labels -> confidence = 0.0.
  - Below threshold: < 60% agreement -> confidence = 0.0.
"""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock

from src.llm.self_consistency import SelfConsistencyChecker

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_classifier(labels: list[str], scores: list) -> MagicMock:
    """Create a mock classifier that returns predetermined results."""
    classifier = MagicMock()
    results = []
    for label, score in zip(labels, scores, strict=False):
        results.append({
            "label": label,
            "score": Decimal(str(score)) if not isinstance(score, Decimal) else score,
            "confidence": Decimal("0.85"),
            "sentences": [],
        })
    classifier.classify.side_effect = results
    return classifier


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestSelfConsistency:
    def test_full_agreement(self):
        """3/3 agree -> agreement=1.0, use the agreed label."""
        checker = SelfConsistencyChecker(n_runs=3, min_agreement=0.60)
        classifier = _mock_classifier(
            labels=["hawkish", "hawkish", "hawkish"],
            scores=[Decimal("0.35"), Decimal("0.30"), Decimal("0.40")],
        )

        result = checker.check(classifier, "Rates will remain elevated.")

        assert result["label"] == "hawkish"
        assert result["agreement"] == 1.0
        assert result["confidence"] == Decimal("1")
        assert classifier.classify.call_count == 3

    def test_majority_agreement(self):
        """2/3 agree -> agreement=0.67, use majority label."""
        checker = SelfConsistencyChecker(n_runs=3, min_agreement=0.60)
        classifier = _mock_classifier(
            labels=["hawkish", "hawkish", "dovish"],
            scores=[Decimal("0.35"), Decimal("0.30"), Decimal("-0.40")],
        )

        result = checker.check(classifier, "Mixed signals from the Fed.")

        assert result["label"] == "hawkish"
        # 2/3 = 0.6667
        assert abs(result["agreement"] - 2 / 3) < 0.01
        # confidence should reflect agreement
        assert result["confidence"] > Decimal("0")

    def test_no_agreement(self):
        """3 different labels -> confidence=0.0."""
        checker = SelfConsistencyChecker(n_runs=3, min_agreement=0.60)
        classifier = _mock_classifier(
            labels=["hawkish", "dovish", "neutral"],
            scores=[Decimal("0.30"), Decimal("-0.40"), Decimal("0.05")],
        )

        result = checker.check(classifier, "Ambiguous statement.")

        # Each label appears once: 1/3 = 0.333 < 0.60 threshold
        assert result["confidence"] == Decimal("0")
        assert result["agreement"] < 0.60

    def test_below_threshold(self):
        """< 60% agreement -> confidence=0.0."""
        # With 5 runs and min_agreement=0.60, need at least 3 agreeing
        checker = SelfConsistencyChecker(n_runs=5, min_agreement=0.60)
        classifier = _mock_classifier(
            labels=["hawkish", "dovish", "neutral", "hawkish", "dovish"],
            scores=[
                Decimal("0.30"),
                Decimal("-0.40"),
                Decimal("0.05"),
                Decimal("0.25"),
                Decimal("-0.35"),
            ],
        )

        result = checker.check(classifier, "Very mixed statement.")

        # 2/5 = 0.40 < 0.60 -> fail
        assert result["confidence"] == Decimal("0")
        assert result["agreement"] < 0.60
