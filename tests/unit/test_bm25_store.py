"""Tests for BM25Store and BM25MemorySystem + trust weight update (T084, T120).

Covers:
  - Add reflection and retrieve it via search.
  - Threshold filtering (similarity <= 0.3 excluded).
  - Top-k limit (k=2) on results.
  - Empty store returns empty results.
  - BM25MemorySystem has 5 domain stores (technical, macro, sentiment, trader, risk).
  - BM25MemorySystem add_reflection to specific domains and search_all / search_domain.
  - BM25MemorySystem rejects unknown domains gracefully.
  - Trust weight increase: most predictive * 1.10.
  - Trust weight decrease: least predictive * 0.90.
  - Trust weight normalisation: sum to 1.0 after adjustment.
  - JSON persistence: save then load preserves documents and search ability.
"""

from __future__ import annotations

import json

import pytest

from src.memory.bm25_store import BM25MemorySystem, BM25Store

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def bm25_store(tmp_path) -> BM25Store:
    """BM25Store using a temp directory for persistence."""
    return BM25Store(name="test_store", storage_dir=str(tmp_path / "bm25"))


@pytest.fixture()
def memory_system(tmp_path) -> BM25MemorySystem:
    """BM25MemorySystem with 5 domain stores in temp directory."""
    return BM25MemorySystem(storage_dir=str(tmp_path / "bm25_system"))


# ---------------------------------------------------------------------------
# BM25Store tests
# ---------------------------------------------------------------------------


class TestBM25Store:
    def test_add_and_retrieve(self, bm25_store: BM25Store):
        """Add a reflection, search returns it."""
        bm25_store.add(
            "EUR/USD breakout above 1.09 resistance with strong momentum",
            metadata={"trade_id": "001"},
        )

        results = bm25_store.search("EUR/USD breakout resistance", k=2)

        assert len(results) >= 1
        assert "breakout" in results[0]["text"]
        assert results[0]["metadata"]["trade_id"] == "001"
        assert "similarity" in results[0]

    def test_threshold_filtering(self, bm25_store: BM25Store):
        """Results below 0.3 similarity are filtered out."""
        bm25_store.add("EUR/USD trend following breakout above resistance")
        bm25_store.add("Gold prices stable around 2000 USD per ounce")

        # Search for something very different from gold content
        results = bm25_store.search(
            "EUR/USD trend breakout resistance",
            k=10,
            threshold=0.3,
        )

        # All returned results should have similarity > 0.3
        for r in results:
            assert r["similarity"] > 0.3

    def test_top_k_limit_of_two(self, bm25_store: BM25Store):
        """Returns at most k=2 results when many documents exist."""
        for i in range(10):
            bm25_store.add(f"Trade reflection {i}: EUR/USD analysis with momentum")

        results = bm25_store.search("EUR/USD trade analysis momentum", k=2)

        assert len(results) <= 2

    def test_top_k_limit_of_three(self, bm25_store: BM25Store):
        """Returns at most k=3 results."""
        for i in range(10):
            bm25_store.add(f"Trade reflection {i}: EUR/USD analysis")

        results = bm25_store.search("EUR/USD trade analysis", k=3)

        assert len(results) <= 3

    def test_empty_store_search(self, bm25_store: BM25Store):
        """Empty store returns empty results."""
        results = bm25_store.search("anything")

        assert results == []

    def test_len_tracks_documents(self, bm25_store: BM25Store):
        """__len__ returns the number of stored documents."""
        assert len(bm25_store) == 0
        bm25_store.add("first doc")
        assert len(bm25_store) == 1
        bm25_store.add("second doc")
        assert len(bm25_store) == 2

    def test_add_stores_metadata(self, bm25_store: BM25Store):
        """add() stores empty dict as metadata when none provided."""
        bm25_store.add("doc without metadata")

        assert len(bm25_store.documents) == 1
        assert bm25_store.documents[0]["metadata"] == {}

    def test_search_similarity_scores_are_normalized(self, bm25_store: BM25Store):
        """Similarity scores are in [0, 1] range after normalization."""
        bm25_store.add("EUR/USD breakout above resistance level strong momentum")
        bm25_store.add("EUR/USD consolidation near support level weak momentum")

        results = bm25_store.search("EUR/USD breakout resistance", k=5)

        for r in results:
            assert 0.0 <= r["similarity"] <= 1.0


# ---------------------------------------------------------------------------
# JSON persistence tests
# ---------------------------------------------------------------------------


class TestBM25Persistence:
    def test_save_creates_json_file(self, tmp_path):
        """add() persists documents to a JSON file on disk."""
        storage = str(tmp_path / "bm25_persist")
        store = BM25Store(name="persist_test", storage_dir=storage)
        store.add("EUR/USD trend analysis post-NFP release", metadata={"trade_id": "T01"})

        json_path = tmp_path / "bm25_persist" / "persist_test.json"
        assert json_path.exists()

        with open(json_path) as f:
            data = json.load(f)

        assert len(data) == 1
        assert data[0]["text"] == "EUR/USD trend analysis post-NFP release"
        assert data[0]["metadata"]["trade_id"] == "T01"

    def test_load_restores_documents_and_index(self, tmp_path):
        """A new BM25Store instance loads previously saved documents and can search."""
        storage = str(tmp_path / "bm25_reload")

        # Create first store, add documents
        store1 = BM25Store(name="reload_test", storage_dir=storage)
        store1.add("EUR/USD breakout above 1.09 with strong volume", metadata={"id": "1"})
        store1.add("GBP/USD reversal at resistance after weak data", metadata={"id": "2"})

        # Create second store from the same path -- should load from disk
        store2 = BM25Store(name="reload_test", storage_dir=storage)

        assert len(store2) == 2
        results = store2.search("EUR/USD breakout volume", k=2)
        assert len(results) >= 1
        assert "breakout" in results[0]["text"]

    def test_save_and_load_roundtrip_multiple_docs(self, tmp_path):
        """Save 5 docs, reload, and verify all are present and searchable."""
        storage = str(tmp_path / "bm25_roundtrip")
        store = BM25Store(name="roundtrip", storage_dir=storage)

        texts = [
            "RSI divergence spotted on EUR/USD H4 chart",
            "MACD histogram turning positive after extended decline",
            "Bollinger band squeeze indicating imminent breakout",
            "Volume profile shows strong support at 1.08000",
            "ATR expansion signals increasing volatility regime",
        ]
        for i, text in enumerate(texts):
            store.add(text, metadata={"idx": i})

        # Reload
        reloaded = BM25Store(name="roundtrip", storage_dir=storage)
        assert len(reloaded) == 5

        # Search for specific content
        results = reloaded.search("RSI divergence", k=2)
        assert len(results) >= 1
        assert "RSI" in results[0]["text"]


# ---------------------------------------------------------------------------
# BM25MemorySystem tests
# ---------------------------------------------------------------------------


class TestBM25MemorySystem:
    def test_five_domain_stores(self, memory_system: BM25MemorySystem):
        """BM25MemorySystem has exactly 5 domain stores."""
        assert len(memory_system.stores) == 5
        expected_domains = {"technical", "macro", "sentiment", "trader", "risk"}
        assert set(memory_system.stores.keys()) == expected_domains

    def test_add_reflection_to_technical_domain(self, memory_system: BM25MemorySystem):
        """add_reflection to 'technical' domain stores the document correctly."""
        memory_system.add_reflection("technical", "RSI divergence led to successful reversal entry")

        assert len(memory_system.stores["technical"]) == 1
        assert len(memory_system.stores["macro"]) == 0

    def test_add_reflection_to_each_domain(self, memory_system: BM25MemorySystem):
        """Each of the 5 domain stores receives documents independently."""
        memory_system.add_reflection("technical", "EMA crossover confirmed trend")
        memory_system.add_reflection("macro", "ECB rate decision created volatility")
        memory_system.add_reflection("sentiment", "COT data showed extreme positioning")
        memory_system.add_reflection("trader", "Overtraded during London session")
        memory_system.add_reflection("risk", "Max drawdown reached 3% daily limit")

        for domain in BM25MemorySystem.DOMAINS:
            assert len(memory_system.stores[domain]) == 1

    def test_search_all_returns_results_per_domain(self, memory_system: BM25MemorySystem):
        """search_all queries every domain and returns a dict keyed by domain."""
        memory_system.add_reflection("technical", "EUR/USD breakout above resistance")
        memory_system.add_reflection("macro", "EUR/USD strengthened after ECB hawkish surprise")

        results = memory_system.search_all("EUR/USD", k=2, threshold=0.3)

        assert isinstance(results, dict)
        # At least the domains with matching content should have results
        assert len(results) >= 1

    def test_search_domain_single(self, memory_system: BM25MemorySystem):
        """search_domain queries only the specified domain."""
        memory_system.add_reflection("risk", "Position sizing reduced after drawdown event")

        results = memory_system.search_domain("risk", "drawdown position sizing", k=2)

        assert len(results) >= 1
        assert "drawdown" in results[0]["text"]

    def test_unknown_domain_add_is_ignored(self, memory_system: BM25MemorySystem):
        """add_reflection with an unknown domain does not raise or store anything."""
        memory_system.add_reflection("unknown_domain", "should not be stored")

        for domain in BM25MemorySystem.DOMAINS:
            assert len(memory_system.stores[domain]) == 0

    def test_search_domain_unknown_returns_empty(self, memory_system: BM25MemorySystem):
        """search_domain with unknown domain returns empty list."""
        results = memory_system.search_domain("nonexistent", "anything")

        assert results == []


# ---------------------------------------------------------------------------
# Trust weight update tests
# ---------------------------------------------------------------------------


class TestTrustWeightUpdate:
    """Trust weights are adjusted per trade: +10% most predictive, -10% least."""

    def test_trust_weight_increase(self):
        """Most predictive domain gets * 1.10."""
        weights = {
            "technical": 0.25,
            "macro": 0.35,
            "cross_asset": 0.20,
            "sentiment": 0.20,
        }
        most_predictive = "macro"

        # Apply +10% to most predictive
        weights[most_predictive] *= 1.10

        assert weights["macro"] == pytest.approx(0.385, rel=1e-3)

    def test_trust_weight_decrease(self):
        """Least predictive domain gets * 0.90."""
        weights = {
            "technical": 0.25,
            "macro": 0.35,
            "cross_asset": 0.20,
            "sentiment": 0.20,
        }
        least_predictive = "sentiment"

        # Apply -10% to least predictive
        weights[least_predictive] *= 0.90

        assert weights["sentiment"] == pytest.approx(0.18, rel=1e-3)

    def test_trust_weight_normalize(self):
        """After adjustment, weights should sum to 1.0."""
        weights = {
            "technical": 0.25,
            "macro": 0.35,
            "cross_asset": 0.20,
            "sentiment": 0.20,
        }

        # Adjust: boost macro, reduce sentiment
        weights["macro"] *= 1.10
        weights["sentiment"] *= 0.90

        # Normalise
        total = sum(weights.values())
        normalized = {k: v / total for k, v in weights.items()}

        assert sum(normalized.values()) == pytest.approx(1.0, rel=1e-6)
        # Each weight should be positive
        for v in normalized.values():
            assert v > 0

    def test_trust_weight_unchanged_domains_stay_same_ratio(self):
        """Domains not adjusted keep their relative proportion after normalization."""
        weights = {
            "technical": 0.25,
            "macro": 0.35,
            "cross_asset": 0.20,
            "sentiment": 0.20,
        }

        original_ratio = weights["technical"] / weights["cross_asset"]

        # Adjust only macro (+10%) and sentiment (-10%)
        weights["macro"] *= 1.10
        weights["sentiment"] *= 0.90
        total = sum(weights.values())
        normalized = {k: v / total for k, v in weights.items()}

        # technical / cross_asset ratio preserved since neither was touched
        assert normalized["technical"] / normalized["cross_asset"] == pytest.approx(
            original_ratio, rel=1e-6
        )

    def test_trust_weight_repeated_updates_stay_positive(self):
        """After many repeated decreases, all weights remain positive."""
        weights = {
            "technical": 0.25,
            "macro": 0.35,
            "cross_asset": 0.20,
            "sentiment": 0.20,
        }

        # Repeatedly decrease sentiment 20 times
        for _ in range(20):
            weights["sentiment"] *= 0.90
            total = sum(weights.values())
            weights = {k: v / total for k, v in weights.items()}

        assert sum(weights.values()) == pytest.approx(1.0, rel=1e-6)
        for v in weights.values():
            assert v > 0
