"""Fin-E5 + FAISS similarity search wrapper."""
from __future__ import annotations

from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


class SimilarityFinder:
    """Find historically similar events using Fin-E5 embeddings + FAISS.

    Encodes event descriptions, searches FAISS index for similar past events,
    returns outcomes with similarity scores.
    """

    def __init__(self, faiss_store):
        self.store = faiss_store

    def find_similar(self, event_description: str, top_k: int = 5) -> list[dict]:
        """Find top-k similar historical events.

        Returns: [{text, outcome, similarity, metadata}, ...]
        """
        results = self.store.search_text(event_description, top_k=top_k)

        formatted = []
        for r in results:
            formatted.append({
                "event_text": r.get("text", ""),
                "outcome": r.get("outcome", "unknown"),
                "similarity": Decimal(str(r.get("similarity", 0))),
                "metadata": {k: v for k, v in r.items()
                           if k not in ("text", "outcome", "similarity")},
            })

        logger.info("similar_events_found", query=event_description[:50],
                   count=len(formatted))

        return formatted

    def store_event(self, event_description: str, outcome: str,
                    metadata: dict | None = None) -> None:
        """Store a new event with its outcome for future retrieval."""
        meta = metadata or {}
        meta["outcome"] = outcome
        self.store.add_text(event_description, meta)
