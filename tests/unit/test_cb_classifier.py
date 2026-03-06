"""Tests for CBClassifier and tone delta computation (T066, T068).

Covers:
  - Hawkish text classification (score > 0.1).
  - Dovish text classification (score < -0.1).
  - Neutral (mixed) text classification.
  - Per-sentence classification with individual labels.
  - Tone delta: hawkish shift (positive delta).
  - Tone delta: no previous meeting (delta = None).

Uses unittest.mock.patch to mock the transformers pipeline.
"""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from src.llm.cb_classifier import CBClassifier

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def mock_pipeline():
    """Provide a mock transformers pipeline."""
    with patch("transformers.pipeline") as mock_pl:
        mock_fn = MagicMock()
        mock_pl.return_value = mock_fn
        yield mock_fn


@pytest.fixture()
def classifier(mock_pipeline) -> CBClassifier:
    """CBClassifier with mocked pipeline (pre-loaded)."""
    clf = CBClassifier()
    clf._pipeline = mock_pipeline
    return clf


# ---------------------------------------------------------------------------
# Classification tests
# ---------------------------------------------------------------------------


class TestCBClassification:
    def test_hawkish_classification(self, classifier: CBClassifier, mock_pipeline):
        """Hawkish text -> label 'hawkish', score > 0.1."""
        mock_pipeline.return_value = [{"label": "HAWKISH", "score": 0.92}]

        result = classifier.classify(
            "The Committee decided to raise rates by 50 basis points. "
            "Inflation remains well above target."
        )

        assert result["label"] == "hawkish"
        assert result["score"] > Decimal("0.1")

    def test_dovish_classification(self, classifier: CBClassifier, mock_pipeline):
        """Dovish text -> label 'dovish', score < -0.1."""
        mock_pipeline.return_value = [{"label": "DOVISH", "score": 0.88}]

        result = classifier.classify(
            "The Committee decided to lower rates by 25 basis points. "
            "Economic activity has slowed considerably."
        )

        assert result["label"] == "dovish"
        assert result["score"] < Decimal("-0.1")

    def test_neutral_classification(self, classifier: CBClassifier, mock_pipeline):
        """Mixed text -> label 'neutral' (score between -0.1 and +0.1)."""
        # Alternate hawkish and dovish per sentence
        mock_pipeline.side_effect = [
            [{"label": "HAWKISH", "score": 0.70}],
            [{"label": "DOVISH", "score": 0.70}],
        ]

        result = classifier.classify(
            "Inflation has risen above target. "
            "However, economic growth has weakened significantly."
        )

        assert result["label"] == "neutral"
        assert Decimal("-0.1") <= result["score"] <= Decimal("0.1")

    def test_per_sentence_classification(self, classifier: CBClassifier, mock_pipeline):
        """Multiple sentences classified individually."""
        mock_pipeline.side_effect = [
            [{"label": "HAWKISH", "score": 0.90}],
            [{"label": "DOVISH", "score": 0.85}],
            [{"label": "HAWKISH", "score": 0.78}],
        ]

        result = classifier.classify(
            "Rates will remain elevated for longer. "
            "Labour market weakness is emerging. "
            "Further tightening may be warranted."
        )

        assert len(result["sentences"]) == 3
        assert result["sentences"][0]["label"] == "hawkish"
        assert result["sentences"][1]["label"] == "dovish"
        assert result["sentences"][2]["label"] == "hawkish"


# ---------------------------------------------------------------------------
# Tone delta tests
# ---------------------------------------------------------------------------


class TestToneDelta:
    def test_tone_delta_hawkish_shift(self, classifier: CBClassifier):
        """current=0.3, previous=-0.2 -> delta=0.5 (hawkish shift)."""
        delta = classifier.compute_tone_delta(
            current_score=Decimal("0.3"),
            previous_score=Decimal("-0.2"),
        )

        assert delta == Decimal("0.5")

    def test_tone_delta_no_previous(self, classifier: CBClassifier):
        """No previous meeting -> delta = None."""
        delta = classifier.compute_tone_delta(
            current_score=Decimal("0.3"),
            previous_score=None,
        )

        assert delta is None
