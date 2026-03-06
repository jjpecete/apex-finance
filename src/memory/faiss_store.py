"""FAISS vector memory for pattern similarity search."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import structlog

logger = structlog.get_logger(__name__)


class FAISSStore:
    """FAISS vector store with IndexFlatIP for cosine similarity.

    Uses Fin-E5 embeddings (768-dim). Thread-safe writes with lock.
    File-based persistence.
    """

    def __init__(self, dimension: int = 768, storage_dir: str = "faiss_data"):
        import faiss
        self.dimension = dimension
        self.storage_dir = Path(storage_dir)
        self.index_path = self.storage_dir / "vectors.faiss"
        self.metadata_path = self.storage_dir / "metadata.json"

        self.index = faiss.IndexFlatIP(dimension)  # Inner product (cosine sim with normalized vecs)
        self.metadata: list[dict] = []

        import threading
        self._lock = threading.Lock()

        self._load()

    def add(self, vector: np.ndarray, metadata: dict | None = None) -> None:
        """Add a single vector with metadata. Thread-safe."""
        with self._lock:
            # Normalize for cosine similarity
            norm = np.linalg.norm(vector)
            if norm > 0:
                vector = vector / norm

            vector = vector.reshape(1, -1).astype(np.float32)
            self.index.add(vector)
            self.metadata.append(metadata or {})
            self._save()

        logger.debug("faiss_vector_added", total=self.index.ntotal)

    def add_text(self, text: str, metadata: dict | None = None) -> None:
        """Encode text with Fin-E5 and add to index."""
        embedding = self._encode(text)
        meta = metadata or {}
        meta["text"] = text
        self.add(embedding, meta)

    def search(self, query_vector: np.ndarray, top_k: int = 5) -> list[dict]:
        """Search for top-k most similar vectors."""
        if self.index.ntotal == 0:
            return []

        # Normalize query
        norm = np.linalg.norm(query_vector)
        if norm > 0:
            query_vector = query_vector / norm

        query = query_vector.reshape(1, -1).astype(np.float32)
        scores, indices = self.index.search(query, min(top_k, self.index.ntotal))

        results = []
        for score, idx in zip(scores[0], indices[0], strict=False):
            if idx < 0 or idx >= len(self.metadata):
                continue
            result = self.metadata[idx].copy()
            result["similarity"] = float(score)
            results.append(result)

        return results

    def search_text(self, query: str, top_k: int = 5) -> list[dict]:
        """Search by text query - encodes with Fin-E5 first."""
        embedding = self._encode(query)
        return self.search(embedding, top_k)

    def _encode(self, text: str) -> np.ndarray:
        """Encode text using Fin-E5 model (lazy loaded)."""
        if not hasattr(self, "_model"):
            from sentence_transformers import SentenceTransformer
            logger.info("loading_embedding_model")
            self._model = SentenceTransformer("intfloat/e5-large-v2")

        # E5 models require "query: " or "passage: " prefix
        embedding = self._model.encode(f"query: {text}", normalize_embeddings=True)
        return np.array(embedding, dtype=np.float32)

    def _save(self) -> None:
        """Persist index and metadata to disk."""
        import faiss
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(self.index_path))
        with open(self.metadata_path, "w") as f:
            json.dump(self.metadata, f, indent=2, default=str)

    def _load(self) -> None:
        """Load index and metadata from disk."""
        import faiss
        if self.index_path.exists() and self.metadata_path.exists():
            self.index = faiss.read_index(str(self.index_path))
            with open(self.metadata_path) as f:
                self.metadata = json.load(f)
            logger.info("faiss_loaded", vectors=self.index.ntotal)

    @property
    def size(self) -> int:
        return self.index.ntotal
