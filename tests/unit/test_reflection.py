"""Unit tests for the ReflectionEngine (execution/reflection.py).

Tests reflection generation, trust weight updates, BM25 storage,
and FAISS storage with mock dependencies.
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.execution.reflection import ReflectionEngine

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def engine() -> ReflectionEngine:
    return ReflectionEngine()


@pytest.fixture()
def engine_with_stores() -> ReflectionEngine:
    """ReflectionEngine with mock BM25 and FAISS stores."""
    bm25_stores = {
        "technical": MagicMock(),
        "macro": MagicMock(),
        "sentiment": MagicMock(),
        "risk": MagicMock(),
    }
    faiss_store = MagicMock()
    return ReflectionEngine(
        bm25_stores=bm25_stores,
        faiss_store=faiss_store,
    )


@pytest.fixture()
def winning_trade() -> dict:
    return {
        "id": "trade_001",
        "pnl_usd": 150.0,
        "pnl_pips": 30,
        "exit_reason": "take_profit",
    }


@pytest.fixture()
def losing_trade() -> dict:
    return {
        "id": "trade_002",
        "pnl_usd": -80.0,
        "pnl_pips": -16,
        "exit_reason": "stop_loss",
    }


@pytest.fixture()
def sample_signal() -> dict:
    return {
        "direction": "LONG",
        "technical_score": 0.85,
        "macro_score": 0.60,
        "cross_asset_score": 0.70,
        "sentiment_score": 0.45,
    }


# ---------------------------------------------------------------------------
# Tests: Initialization
# ---------------------------------------------------------------------------


class TestReflectionEngineInit:
    """Tests for ReflectionEngine initialization."""

    def test_default_weights(self, engine: ReflectionEngine) -> None:
        """Default weights should sum to 1.0."""
        weights = engine.get_weights()
        assert len(weights) == 4
        assert abs(sum(weights.values()) - 1.0) < 1e-10

    def test_custom_weights(self) -> None:
        """Custom initial weights should be preserved."""
        custom = {
            "technical": 0.40,
            "macro": 0.30,
            "cross_asset": 0.15,
            "sentiment": 0.15,
        }
        engine = ReflectionEngine(initial_weights=custom)
        assert engine.get_weights()["technical"] == 0.40

    def test_default_adjustment_step(self, engine: ReflectionEngine) -> None:
        """Default adjustment step should be 0.10."""
        assert engine.adjustment_step == 0.10


# ---------------------------------------------------------------------------
# Tests: Reflect - Profitable trade
# ---------------------------------------------------------------------------


class TestReflectProfitable:
    """Tests for reflect() with winning trades."""

    def test_winning_trade_reflection(
        self, engine: ReflectionEngine, winning_trade: dict, sample_signal: dict
    ) -> None:
        """Winning trade should produce a valid reflection dict."""
        result = engine.reflect(winning_trade, sample_signal)
        assert "reflection_text" in result
        assert "most_predictive" in result
        assert "least_predictive" in result
        assert "lesson_summary" in result
        assert "weights_before" in result
        assert "weights_after" in result

    def test_winning_trade_most_predictive(
        self, engine: ReflectionEngine, winning_trade: dict, sample_signal: dict
    ) -> None:
        """For a winning trade, highest-scoring component is most predictive."""
        result = engine.reflect(winning_trade, sample_signal)
        # technical has the highest score (0.85)
        assert result["most_predictive"] == "technical"
        # sentiment has the lowest score (0.45)
        assert result["least_predictive"] == "sentiment"

    def test_winning_trade_weight_increase(
        self, engine: ReflectionEngine, winning_trade: dict, sample_signal: dict
    ) -> None:
        """Most predictive component's weight should increase after a win."""
        weights_before = engine.get_weights().copy()
        result = engine.reflect(winning_trade, sample_signal)
        weights_after = result["weights_after"]

        # Technical (most predictive) should have higher relative weight
        # (after normalization, the absolute value may differ)
        before_ratio = weights_before["technical"] / weights_before["sentiment"]
        after_ratio = weights_after["technical"] / weights_after["sentiment"]
        assert after_ratio > before_ratio


# ---------------------------------------------------------------------------
# Tests: Reflect - Losing trade
# ---------------------------------------------------------------------------


class TestReflectLosing:
    """Tests for reflect() with losing trades."""

    def test_losing_trade_reflection(
        self, engine: ReflectionEngine, losing_trade: dict, sample_signal: dict
    ) -> None:
        """Losing trade should produce a valid reflection dict."""
        result = engine.reflect(losing_trade, sample_signal)
        assert "reflection_text" in result

    def test_losing_trade_most_predictive(
        self, engine: ReflectionEngine, losing_trade: dict, sample_signal: dict
    ) -> None:
        """For a losing trade, lowest-scoring component is most predictive."""
        result = engine.reflect(losing_trade, sample_signal)
        # When losing, the LOWEST scorer was "most predictive" (it correctly
        # predicted low confidence). The highest scorer was LEAST predictive.
        assert result["most_predictive"] == "sentiment"  # lowest = 0.45
        assert result["least_predictive"] == "technical"  # highest = 0.85

    def test_losing_trade_weight_adjustment(
        self, engine: ReflectionEngine, losing_trade: dict, sample_signal: dict
    ) -> None:
        """After a loss, the least predictive component should shrink."""
        weights_before = engine.get_weights().copy()
        result = engine.reflect(losing_trade, sample_signal)
        weights_after = result["weights_after"]

        # Technical (least predictive in a loss) should decrease relatively
        before_ratio = weights_before["technical"] / weights_before["sentiment"]
        after_ratio = weights_after["technical"] / weights_after["sentiment"]
        assert after_ratio < before_ratio


# ---------------------------------------------------------------------------
# Tests: Trust weight normalization
# ---------------------------------------------------------------------------


class TestTrustWeightNormalization:
    """Tests for _update_trust_weights normalization."""

    def test_weights_sum_to_one(
        self, engine: ReflectionEngine, winning_trade: dict, sample_signal: dict
    ) -> None:
        """Weights should always sum to 1.0 after update."""
        engine.reflect(winning_trade, sample_signal)
        total = sum(engine.get_weights().values())
        assert abs(total - 1.0) < 1e-10

    def test_multiple_reflections_sum_to_one(
        self, engine: ReflectionEngine, winning_trade: dict, losing_trade: dict, sample_signal: dict
    ) -> None:
        """Weights should still sum to 1.0 after multiple reflections."""
        engine.reflect(winning_trade, sample_signal)
        engine.reflect(losing_trade, sample_signal)
        engine.reflect(winning_trade, sample_signal)
        total = sum(engine.get_weights().values())
        assert abs(total - 1.0) < 1e-10


# ---------------------------------------------------------------------------
# Tests: BM25 and FAISS storage
# ---------------------------------------------------------------------------


class TestStorage:
    """Tests for reflection storage in BM25 and FAISS."""

    def test_stores_in_bm25(
        self, engine_with_stores: ReflectionEngine, winning_trade: dict, sample_signal: dict
    ) -> None:
        """Reflection should be stored in all domain BM25 stores."""
        engine_with_stores.reflect(winning_trade, sample_signal)
        for domain_store in engine_with_stores.bm25_stores.values():
            domain_store.add.assert_called_once()

    def test_stores_in_faiss(
        self, engine_with_stores: ReflectionEngine, winning_trade: dict, sample_signal: dict
    ) -> None:
        """Reflection should be stored in FAISS."""
        engine_with_stores.reflect(winning_trade, sample_signal)
        engine_with_stores.faiss_store.add_text.assert_called_once()

    def test_no_faiss_no_error(
        self, engine: ReflectionEngine, winning_trade: dict, sample_signal: dict
    ) -> None:
        """No FAISS store should not cause an error."""
        engine.reflect(winning_trade, sample_signal)

    def test_no_bm25_stores_no_error(self, winning_trade: dict, sample_signal: dict) -> None:
        """Empty BM25 stores should not cause an error."""
        engine = ReflectionEngine(bm25_stores={})
        engine.reflect(winning_trade, sample_signal)


# ---------------------------------------------------------------------------
# Tests: Lesson text
# ---------------------------------------------------------------------------


class TestLessonText:
    """Tests for the generated lesson summary text."""

    def test_lesson_contains_direction(
        self, engine: ReflectionEngine, winning_trade: dict, sample_signal: dict
    ) -> None:
        """Lesson should contain the trade direction."""
        result = engine.reflect(winning_trade, sample_signal)
        assert "LONG" in result["lesson_summary"]

    def test_lesson_contains_exit_reason(
        self, engine: ReflectionEngine, winning_trade: dict, sample_signal: dict
    ) -> None:
        """Lesson should contain the exit reason."""
        result = engine.reflect(winning_trade, sample_signal)
        assert "take_profit" in result["lesson_summary"]

    def test_lesson_contains_pnl(
        self, engine: ReflectionEngine, winning_trade: dict, sample_signal: dict
    ) -> None:
        """Lesson should contain PnL information."""
        result = engine.reflect(winning_trade, sample_signal)
        assert "30" in result["lesson_summary"]


# ---------------------------------------------------------------------------
# Tests: get_weights
# ---------------------------------------------------------------------------


class TestGetWeights:
    """Tests for get_weights method."""

    def test_returns_copy(self, engine: ReflectionEngine) -> None:
        """get_weights should return a copy, not the internal dict."""
        weights = engine.get_weights()
        weights["technical"] = 999.0
        # Internal state should be unchanged
        assert engine.get_weights()["technical"] != 999.0
