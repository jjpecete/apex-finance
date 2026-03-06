"""Order management - placement, retry logic, execution timing."""
from __future__ import annotations

import time
from datetime import UTC, datetime
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)

class OrderManager:
    """Manages order placement on OANDA with retry and timing logic."""

    def __init__(self, oanda_client, config):
        self.oanda = oanda_client
        self.config = config
        self._retry_queue: list[dict] = []

    def execute_signal(self, signal) -> dict | None:
        """Place order for an approved signal.

        Returns execution result dict or None if failed after max retries.
        Retry policy: 60s intervals, max 5 attempts. After 5 failures,
        mark signal as EXPIRED.
        """
        # Check execution timing (FR-023)
        if not self._is_preferred_window(signal):
            logger.info("signal_queued", reason="outside_preferred_window",
                       signal_id=str(signal.id))
            self._retry_queue.append({"signal": signal, "attempts": 0})
            return None

        return self._place_with_retry(signal)

    def _place_with_retry(self, signal, max_attempts: int = 5) -> dict | None:
        """Place order with retry logic per oanda_client.md contract."""
        pair = "EUR_USD"
        # Units: positive for LONG, negative for SHORT
        units = signal.position_size_units
        if signal.direction.value.upper() == "SHORT":
            units = -abs(units)

        sl = f"{signal.stop_loss:.5f}"
        tp = f"{signal.take_profit:.5f}"

        for attempt in range(1, max_attempts + 1):
            try:
                logger.info("order_attempt", attempt=attempt,
                           pair=pair, units=units, sl=sl, tp=tp)

                result = self.oanda.place_order(
                    pair=pair,
                    units=units,
                    stop_loss=sl,
                    take_profit=tp,
                )

                fill_price = Decimal(result.get("price", "0"))
                slippage = abs(fill_price - signal.entry_price) * Decimal("10000")

                logger.info("order_filled",
                           trade_id=result.get("tradeOpened", {}).get("tradeID"),
                           fill_price=str(fill_price),
                           slippage_pips=float(slippage))

                return {
                    "trade_id": result.get("tradeOpened", {}).get("tradeID", ""),
                    "fill_price": fill_price,
                    "slippage_pips": slippage,
                    "timestamp": datetime.now(UTC),
                }

            except Exception as e:
                logger.warning("order_failed", attempt=attempt, error=str(e))
                if attempt < max_attempts:
                    time.sleep(60)
                else:
                    logger.error("order_max_retries", signal_id=str(signal.id))
                    return None

        return None

    def _is_preferred_window(self, signal) -> bool:
        """Check if current time is in preferred execution window.

        Preferred: 12:00-17:00 GMT (London/NY overlap).
        Outside preferred + confidence < 0.70 -> queue.
        Asian session (23:00-07:00) requires confidence > 0.70.
        """
        now = datetime.now(UTC)
        hour = now.hour
        confidence = float(signal.confidence)

        # Preferred window: 12-17 GMT
        if 12 <= hour < 17:
            return True

        # High confidence signals execute anytime
        if confidence >= 0.70:
            return True

        # Asian session with low confidence -> queue
        if hour >= 23 or hour < 7:
            logger.info("asian_session_queue", confidence=confidence)
            return False

        # Other off-hours with low confidence -> queue
        return False

    def process_retry_queue(self) -> None:
        """Process queued signals. Expire those older than 12 hours."""
        now = datetime.now(UTC)
        remaining = []

        for item in self._retry_queue:
            signal = item["signal"]
            age_hours = (now - signal.timestamp).total_seconds() / 3600

            if age_hours > 12:
                logger.info("signal_expired_from_queue", signal_id=str(signal.id))
                continue

            if self._is_preferred_window(signal):
                result = self._place_with_retry(signal)
                if result is None:
                    remaining.append(item)
            else:
                remaining.append(item)

        self._retry_queue = remaining
