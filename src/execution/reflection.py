"""Post-trade reflection - analyzes closed trades and updates trust weights."""
from __future__ import annotations

import structlog

logger = structlog.get_logger(__name__)

class ReflectionEngine:
    """Generates post-trade reflections and updates analyst trust weights."""

    def __init__(self, bm25_stores: dict | None = None, faiss_store=None,
                 initial_weights: dict | None = None):
        self.bm25_stores = bm25_stores or {}
        self.faiss_store = faiss_store
        self.weights = initial_weights or {
            "technical": 0.25,
            "macro": 0.35,
            "cross_asset": 0.20,
            "sentiment": 0.20,
        }
        self.adjustment_step = 0.10  # +-10% per trade

    def reflect(self, trade: dict, signal: dict) -> dict:
        """Generate reflection for a closed trade.

        Analyzes which component scores were most/least predictive.
        Stores reflection in BM25 memory stores.
        Updates trust weights.
        """
        # Determine trade outcome
        was_profitable = trade.get("pnl_usd", 0) > 0

        # Analyze component predictiveness
        components = {
            "technical": float(signal.get("technical_score", 0)),
            "macro": float(signal.get("macro_score", 0)),
            "cross_asset": float(signal.get("cross_asset_score", 0)),
            "sentiment": float(signal.get("sentiment_score", 0)),
        }

        # Most/least predictive based on trade outcome
        sorted_components = sorted(components.items(), key=lambda x: x[1], reverse=True)

        if was_profitable:
            most_predictive = sorted_components[0][0]
            least_predictive = sorted_components[-1][0]
        else:
            # If trade lost, the highest-scoring component was LEAST predictive
            most_predictive = sorted_components[-1][0]
            least_predictive = sorted_components[0][0]

        # Generate lesson summary
        direction = signal.get("direction", "UNKNOWN")
        exit_reason = trade.get("exit_reason", "unknown")
        pnl = trade.get("pnl_pips", 0)

        lesson = (
            f"{direction} trade exited via {exit_reason} for {pnl} pips. "
            f"Most predictive: {most_predictive}. "
            f"Least predictive: {least_predictive}."
        )

        # Store in BM25 memory stores
        self._store_reflection(lesson, most_predictive, least_predictive, trade, signal)

        # Update trust weights (FR-031)
        weights_before = dict(self.weights)
        self._update_trust_weights(most_predictive, least_predictive)
        weights_after = dict(self.weights)

        logger.info("reflection_complete",
                    trade_id=trade.get("id"),
                    most_predictive=most_predictive,
                    least_predictive=least_predictive,
                    weights_before=weights_before,
                    weights_after=weights_after)

        return {
            "reflection_text": lesson,
            "most_predictive": most_predictive,
            "least_predictive": least_predictive,
            "lesson_summary": lesson,
            "weights_before": weights_before,
            "weights_after": weights_after,
        }

    def _update_trust_weights(self, most_predictive: str, least_predictive: str) -> None:
        """Adjust analyst trust weights +-10% per trade, normalize to sum 1.0."""
        step = self.adjustment_step

        # Adjust
        self.weights[most_predictive] *= (1 + step)
        self.weights[least_predictive] *= (1 - step)

        # Normalize to sum 1.0
        total = sum(self.weights.values())
        if total > 0:
            self.weights = {k: v / total for k, v in self.weights.items()}

        logger.info("trust_weights_updated", weights=self.weights)

    def _store_reflection(self, lesson, most_predictive, least_predictive,
                          trade, signal) -> None:
        """Store reflection in domain-specific BM25 memory stores."""
        # Store in all relevant domain stores
        for domain in ["technical", "macro", "sentiment", "risk"]:
            if domain in self.bm25_stores:
                self.bm25_stores[domain].add(
                    text=lesson,
                    metadata={
                        "trade_id": trade.get("id"),
                        "most_predictive": most_predictive,
                        "least_predictive": least_predictive,
                        "pnl": trade.get("pnl_pips"),
                    }
                )

        # Store event embedding in FAISS
        if self.faiss_store is not None:
            self.faiss_store.add_text(lesson, metadata={"trade_id": trade.get("id")})

    def get_weights(self) -> dict:
        """Get current trust weights."""
        return dict(self.weights)
