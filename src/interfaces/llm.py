"""LLM service protocol interfaces (T017).

Defines contracts for central-bank speech classification, headline
sentiment analysis, historical similarity retrieval, and confidence
modulation via language models.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from decimal import Decimal

    from src.interfaces.signals import SignalDirection

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class CBClassification:
    """Central-bank speech classification result."""

    label: str  # "hawkish" | "dovish" | "neutral"
    score: Decimal  # -1 (dovish) to 1 (hawkish)
    confidence: Decimal
    tone_delta: Decimal | None = None


@dataclass
class SentimentResult:
    """Single headline sentiment score."""

    score: Decimal
    label: str


@dataclass
class SimilarityMatch:
    """A historical event retrieved by embedding similarity."""

    event_text: str
    outcome: str
    similarity: Decimal


# ---------------------------------------------------------------------------
# Protocol interfaces
# ---------------------------------------------------------------------------


@runtime_checkable
class CBClassifier(Protocol):
    """Contract for classifying central-bank communications."""

    def classify(self, text: str) -> CBClassification: ...


@runtime_checkable
class SentimentAnalyzer(Protocol):
    """Contract for scoring news headline sentiment."""

    def analyze(self, headlines: list[str]) -> list[SentimentResult]: ...


@runtime_checkable
class SimilarityFinder(Protocol):
    """Contract for finding historically similar market events."""

    def find_similar(
        self, embedding: list[float], top_k: int = 5
    ) -> list[SimilarityMatch]: ...


@runtime_checkable
class ConfidenceModulator(Protocol):
    """Contract for LLM-based confidence adjustment."""

    def modulate(
        self,
        base_confidence: Decimal,
        direction: SignalDirection,
        context: dict,
    ) -> Decimal: ...
