"""BM25 text memory stores for post-trade reflections (5 domain-specific stores)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import ClassVar

import structlog
from rank_bm25 import BM25Okapi

logger = structlog.get_logger(__name__)


class BM25Store:
    """Single BM25 memory store for text-based similarity search.

    Stores structured reflections, retrieves top-k by text similarity
    with threshold filtering (similarity > 0.3).
    """

    def __init__(self, name: str, storage_dir: str = "bm25_stores"):
        self.name = name
        self.storage_path = Path(storage_dir) / f"{name}.json"
        self.documents: list[dict] = []
        self._corpus: list[list[str]] = []  # Tokenized docs
        self._bm25: BM25Okapi | None = None
        self._load()

    def add(self, text: str, metadata: dict | None = None) -> None:
        """Add a reflection to the store."""
        doc = {
            "text": text,
            "metadata": metadata or {},
        }
        self.documents.append(doc)
        self._rebuild_index()
        self._save()
        logger.debug("bm25_doc_added", store=self.name, total=len(self.documents))

    def search(self, query: str, k: int = 2, threshold: float = 0.3) -> list[dict]:
        """Retrieve top-k documents by BM25 similarity above threshold."""
        if not self.documents or self._bm25 is None:
            return []

        tokenized_query = self._tokenize(query)
        scores = self._bm25.get_scores(tokenized_query)

        max_score = float(max(scores))
        min_score = float(min(scores))

        # Normalize scores to [0, 1] using min-max when scores are negative
        # (BM25 IDF is negative with very few documents)
        if max_score <= 0:
            # Fallback: use token overlap for single/few document cases
            query_set = set(tokenized_query)
            normalized = []
            for i, doc_tokens in enumerate(self._corpus):
                overlap = len(query_set & set(doc_tokens)) / max(len(query_set), 1)
                normalized.append((i, overlap))
        elif max_score == min_score:
            normalized = [(i, 1.0) for i in range(len(scores))]
        else:
            normalized = [(i, float(s) / max_score) for i, s in enumerate(scores)]

        # Filter by threshold and sort
        filtered = [(i, s) for i, s in normalized if s > threshold]
        filtered.sort(key=lambda x: x[1], reverse=True)

        results = []
        for idx, score in filtered[:k]:
            doc = self.documents[idx].copy()
            doc["similarity"] = score
            results.append(doc)

        return results

    def _tokenize(self, text: str) -> list[str]:
        """Simple whitespace + lowercase tokenization."""
        return text.lower().split()

    def _rebuild_index(self) -> None:
        """Rebuild BM25 index from all documents."""
        self._corpus = [self._tokenize(doc["text"]) for doc in self.documents]
        if self._corpus:
            self._bm25 = BM25Okapi(self._corpus)
        else:
            self._bm25 = None

    def _save(self) -> None:
        """Persist documents to JSON file."""
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.storage_path, "w") as f:
            json.dump(self.documents, f, indent=2, default=str)

    def _load(self) -> None:
        """Load documents from JSON file and rebuild index."""
        if self.storage_path.exists():
            with open(self.storage_path) as f:
                self.documents = json.load(f)
            self._rebuild_index()
            logger.info("bm25_loaded", store=self.name, count=len(self.documents))

    def __len__(self) -> int:
        return len(self.documents)


class BM25MemorySystem:
    """5 domain-specific BM25 memory stores (FR-030).

    Stores: technical, macro, sentiment, trader, risk.
    Each queried independently with k=2, threshold > 0.3.
    """

    DOMAINS: ClassVar[list[str]] = ["technical", "macro", "sentiment", "trader", "risk"]

    def __init__(self, storage_dir: str = "bm25_stores"):
        self.stores: dict[str, BM25Store] = {
            domain: BM25Store(f"{domain}_memory", storage_dir)
            for domain in self.DOMAINS
        }

    def add_reflection(self, domain: str, text: str, metadata: dict | None = None) -> None:
        """Add reflection to a specific domain store."""
        if domain not in self.stores:
            logger.warning("unknown_domain", domain=domain, available=self.DOMAINS)
            return
        self.stores[domain].add(text, metadata)

    def search_all(self, query: str, k: int = 2, threshold: float = 0.3) -> dict[str, list[dict]]:
        """Search ALL domain stores and return results per domain."""
        results = {}
        for domain, store in self.stores.items():
            matches = store.search(query, k=k, threshold=threshold)
            if matches:
                results[domain] = matches
        return results

    def search_domain(self, domain: str, query: str, k: int = 2,
                      threshold: float = 0.3) -> list[dict]:
        """Search a single domain store."""
        if domain not in self.stores:
            return []
        return self.stores[domain].search(query, k=k, threshold=threshold)
