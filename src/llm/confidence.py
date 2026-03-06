"""Confidence modulation - combines CB + sentiment + self-consistency."""
from __future__ import annotations

from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)

class ConfidenceModulator:
    """Modulate signal confidence based on LLM analysis.

    Constraint: |adjustment| <= 0.15 (+/-15%)
    Constraint: NEVER invert signal direction
    """

    MAX_MODULATION = Decimal("0.15")

    def modulate(self, base_confidence: Decimal, direction, context: dict) -> Decimal:
        """Calculate final confidence after LLM modulation.

        Inputs from LLM analysis:
        - CB classification (hawkish/dovish) and tone delta
        - News sentiment average
        - Self-consistency agreement level

        Returns: adjusted confidence (base + adjustment, clamped)
        """
        cb_result = context.get("cb_classification", {})
        sentiment_avg = context.get("news_sentiment", Decimal("0"))
        self_consistency = context.get("self_consistency", {})

        # Skip modulation if self-consistency failed
        if self_consistency.get("confidence", Decimal("0")) == Decimal("0"):
            logger.info("modulation_skipped", reason="self_consistency_failed")
            return base_confidence

        # Calculate LLM adjustment
        adjustment = Decimal("0")

        # CB tone delta contribution (40% weight)
        cb_score = cb_result.get("score", Decimal("0"))
        if direction.value == "LONG":
            adjustment += cb_score * Decimal("0.06")  # hawkish USD = negative for EUR long
        else:
            adjustment -= cb_score * Decimal("0.06")

        # News sentiment contribution (30% weight)
        if isinstance(sentiment_avg, (int, float)):
            sentiment_avg = Decimal(str(sentiment_avg))
        adjustment += sentiment_avg * Decimal("0.045")

        # Self-consistency agreement bonus (30% weight)
        agreement = self_consistency.get("agreement", 0.6)
        if agreement >= 0.9:
            adjustment += Decimal("0.045")
        elif agreement >= 0.6:
            adjustment += Decimal("0.02")

        # Clamp to +/-15%
        adjustment = max(-self.MAX_MODULATION, min(self.MAX_MODULATION, adjustment))

        final = base_confidence + adjustment
        # Keep in [0, 1]
        final = max(Decimal("0"), min(Decimal("1"), final))

        logger.info("confidence_modulated",
                   base=float(base_confidence),
                   adjustment=float(adjustment),
                   final=float(final))

        return final
