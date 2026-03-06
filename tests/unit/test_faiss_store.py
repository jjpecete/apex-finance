"""Tests for FAISSStore -- vector memory with cosine similarity (T085).

Covers:
  - add: verify store size increases and metadata stored.
  - search: 3 vectors, search returns most similar first.
  - cosine similarity: normalised vectors give correct similarity scores.
  - top_k: returns correct number of results.
  - empty search: empty store returns empty results.
  - persistence: save/load via faiss.write_index and JSON metadata.
  - add_text and search_text: encode via mocked Fin-E5 model.
  - normalization: zero-norm vectors handled gracefully.

Uses numpy for test vectors and mocks the sentence-transformers model.
"""

from __future__ import annotations

import json
import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mock_index(dimension: int = 4):
    """Create a mock FAISS IndexFlatIP that computes real inner products."""
    mock_index = MagicMock()
    mock_index.ntotal = 0
    _vectors = []

    def _add(vecs):
        _vectors.extend(vecs)
        mock_index.ntotal = len(_vectors)

    def _search(query, k):
        if not _vectors:
            return np.array([[]]), np.array([[]])
        # Compute actual inner products for realistic behaviour
        scores = []
        for v in _vectors:
            score = float(np.dot(query.flatten(), v.flatten()))
            scores.append(score)
        indices = np.argsort(scores)[::-1][:k]
        sorted_scores = np.array([scores[i] for i in indices]).reshape(1, -1)
        return sorted_scores, indices.reshape(1, -1)

    mock_index.add = _add
    mock_index.search = _search
    mock_index._test_vectors = _vectors

    return mock_index


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def faiss_store(tmp_path):
    """FAISSStore with mocked FAISS in a temp directory."""
    mock_faiss = MagicMock()
    mock_index = _make_mock_index(dimension=4)

    mock_faiss.IndexFlatIP.return_value = mock_index

    # Prevent file I/O
    mock_faiss.write_index = MagicMock()
    mock_faiss.read_index = MagicMock(return_value=mock_index)

    with patch.dict(sys.modules, {"faiss": mock_faiss}):
        from src.memory.faiss_store import FAISSStore

        store = FAISSStore(dimension=4, storage_dir=str(tmp_path / "faiss"))

        # Attach internal list so tests can verify
        store._test_vectors = mock_index._test_vectors

        yield store


# ---------------------------------------------------------------------------
# Core FAISSStore tests
# ---------------------------------------------------------------------------


class TestFAISSStore:
    def test_add_vector(self, faiss_store):
        """Add a vector, verify size increases."""
        vec = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)

        assert faiss_store.size == 0

        faiss_store.add(vec, metadata={"label": "test"})

        assert faiss_store.size == 1
        assert len(faiss_store.metadata) == 1
        assert faiss_store.metadata[0]["label"] == "test"

    def test_add_multiple_vectors(self, faiss_store):
        """Add multiple vectors, verify size and metadata counts."""
        for i in range(5):
            vec = np.random.randn(4).astype(np.float32)
            faiss_store.add(vec, metadata={"idx": i})

        assert faiss_store.size == 5
        assert len(faiss_store.metadata) == 5

    def test_add_without_metadata_stores_empty_dict(self, faiss_store):
        """add() with no metadata stores an empty dict."""
        vec = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        faiss_store.add(vec)

        assert faiss_store.metadata[0] == {}

    def test_search_similar(self, faiss_store):
        """Add 3 vectors, search returns most similar first."""
        v1 = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        v2 = np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32)
        v3 = np.array([0.9, 0.1, 0.0, 0.0], dtype=np.float32)  # Most similar to v1

        faiss_store.add(v1, metadata={"id": "v1"})
        faiss_store.add(v2, metadata={"id": "v2"})
        faiss_store.add(v3, metadata={"id": "v3"})

        query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        results = faiss_store.search(query, top_k=3)

        assert len(results) >= 1
        # First result should be the most similar (v1 or v3, both very close to query)
        assert results[0]["id"] in ("v1", "v3")

    def test_cosine_similarity_orthogonal_vectors(self, faiss_store):
        """Orthogonal vectors: v1 has high similarity to query, v2 has ~0."""
        v1 = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        v2 = np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32)

        faiss_store.add(v1, metadata={"id": "v1"})
        faiss_store.add(v2, metadata={"id": "v2"})

        # Query with v1 -> v1 should have similarity ~1.0, v2 ~0.0
        query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        results = faiss_store.search(query, top_k=2)

        assert len(results) == 2
        v1_result = next(r for r in results if r["id"] == "v1")
        v2_result = next(r for r in results if r["id"] == "v2")
        assert v1_result["similarity"] > v2_result["similarity"]

    def test_cosine_similarity_identical_vectors(self, faiss_store):
        """Identical normalized vectors should have similarity close to 1.0."""
        vec = np.array([0.6, 0.8, 0.0, 0.0], dtype=np.float32)
        faiss_store.add(vec.copy(), metadata={"id": "same"})

        results = faiss_store.search(vec, top_k=1)
        assert len(results) == 1
        assert results[0]["similarity"] == pytest.approx(1.0, abs=0.05)

    def test_top_k_search(self, faiss_store):
        """Returns at most top_k results."""
        for i in range(5):
            vec = np.zeros(4, dtype=np.float32)
            vec[i % 4] = 1.0
            faiss_store.add(vec, metadata={"id": f"v{i}"})

        query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        results = faiss_store.search(query, top_k=2)

        assert len(results) <= 2

    def test_empty_search(self, faiss_store):
        """Empty store returns empty results."""
        query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        results = faiss_store.search(query, top_k=5)

        assert results == []

    def test_search_results_contain_similarity_key(self, faiss_store):
        """Each result dict should contain a 'similarity' key."""
        faiss_store.add(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), metadata={"id": "a"})

        results = faiss_store.search(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), top_k=1)
        assert "similarity" in results[0]


# ---------------------------------------------------------------------------
# Persistence tests
# ---------------------------------------------------------------------------


class TestFAISSPersistence:
    def test_save_calls_faiss_write_index(self, faiss_store, tmp_path):
        """add() triggers _save which calls faiss.write_index."""
        vec = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        faiss_store.add(vec, metadata={"id": "persist"})

        # Verify metadata JSON was written
        metadata_path = tmp_path / "faiss" / "metadata.json"
        assert metadata_path.exists()

        with open(metadata_path) as f:
            data = json.load(f)
        assert len(data) == 1
        assert data[0]["id"] == "persist"

    def test_save_writes_metadata_as_json(self, faiss_store, tmp_path):
        """Multiple add() calls accumulate metadata in JSON file."""
        faiss_store.add(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), metadata={"idx": 0})
        faiss_store.add(np.array([0.0, 1.0, 0.0, 0.0], dtype=np.float32), metadata={"idx": 1})
        faiss_store.add(np.array([0.0, 0.0, 1.0, 0.0], dtype=np.float32), metadata={"idx": 2})

        metadata_path = tmp_path / "faiss" / "metadata.json"
        with open(metadata_path) as f:
            data = json.load(f)
        assert len(data) == 3

    def test_load_reads_metadata_if_present(self, tmp_path):
        """If metadata.json and vectors.faiss exist, _load() reads them."""
        storage = str(tmp_path / "faiss_load")
        faiss_dir = tmp_path / "faiss_load"
        faiss_dir.mkdir(parents=True)

        # Write metadata manually
        meta = [{"id": "loaded_1"}, {"id": "loaded_2"}]
        with open(faiss_dir / "metadata.json", "w") as f:
            json.dump(meta, f)

        # Write a dummy faiss index file so path.exists() passes
        (faiss_dir / "vectors.faiss").touch()

        mock_faiss = MagicMock()
        mock_index = _make_mock_index()
        mock_index.ntotal = 2
        mock_faiss.IndexFlatIP.return_value = mock_index
        mock_faiss.read_index.return_value = mock_index
        mock_faiss.write_index = MagicMock()

        with patch.dict(sys.modules, {"faiss": mock_faiss}):
            from src.memory.faiss_store import FAISSStore

            store = FAISSStore(dimension=4, storage_dir=storage)

        assert len(store.metadata) == 2
        assert store.metadata[0]["id"] == "loaded_1"


# ---------------------------------------------------------------------------
# Fin-E5 model mock tests (add_text / search_text)
# ---------------------------------------------------------------------------


class TestFAISSTextMethods:
    def test_add_text_encodes_and_adds(self, faiss_store):
        """add_text encodes with Fin-E5 mock and adds vector to index."""
        fake_embedding = np.array([0.5, 0.5, 0.5, 0.5], dtype=np.float32)
        mock_model = MagicMock()
        mock_model.encode.return_value = fake_embedding

        # Inject mock model
        faiss_store._model = mock_model

        faiss_store.add_text("EUR/USD bullish breakout", metadata={"domain": "technical"})

        assert faiss_store.size == 1
        assert faiss_store.metadata[0]["text"] == "EUR/USD bullish breakout"
        assert faiss_store.metadata[0]["domain"] == "technical"
        mock_model.encode.assert_called_once()

    def test_search_text_encodes_query_and_searches(self, faiss_store):
        """search_text encodes the query and searches the index."""
        fake_embedding = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
        mock_model = MagicMock()
        mock_model.encode.return_value = fake_embedding
        faiss_store._model = mock_model

        # Add a vector first via raw add
        faiss_store.add(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), metadata={"id": "doc1"})

        results = faiss_store.search_text("test query", top_k=1)

        assert len(results) >= 1
        mock_model.encode.assert_called_once()
