"""Economic surprise calculator (T037).

Deterministic functions for computing standardized economic surprises,
classifying event tiers, and determining significance thresholds per
the APEX event-driven strategy (Strategy C).
"""

from __future__ import annotations

import math

import structlog

logger = structlog.get_logger("apex.data.surprise")


# ---------------------------------------------------------------------------
# Event tier classification
# ---------------------------------------------------------------------------

TIER_1_EVENTS: list[str] = [
    "FOMC",
    "NFP",
    "Non-Farm Payrolls",
    "ECB",
    "ECB_RATE_DECISION",
]

TIER_2_EVENTS: list[str] = [
    "CPI",
    "PMI",
    "Retail Sales",
    "GDP",
    "RETAIL_SALES",
]

_TIER_1_THRESHOLD: float = 0.75
_TIER_2_THRESHOLD: float = 1.0


# ---------------------------------------------------------------------------
# Core functions
# ---------------------------------------------------------------------------


def calculate_surprise(
    actual: float,
    forecast: float,
    historical_std: float,
) -> float:
    """Compute a standardized surprise score.

    Parameters
    ----------
    actual:
        Released economic figure.
    forecast:
        Consensus forecast prior to the release.
    historical_std:
        Standard deviation of historical surprises for this indicator.

    Returns
    -------
    float
        Standardized surprise: ``(actual - forecast) / historical_std``.

    Raises
    ------
    ValueError
        If *historical_std* is zero or negative.
    """
    if historical_std <= 0:
        raise ValueError(
            f"historical_std must be positive, got {historical_std}"
        )

    surprise = (actual - forecast) / historical_std
    logger.debug(
        "surprise_calculated",
        actual=actual,
        forecast=forecast,
        historical_std=historical_std,
        surprise=surprise,
    )
    return surprise


def classify_event_tier(event_name: str) -> int:
    """Classify an economic event into a tier.

    Parameters
    ----------
    event_name:
        Name of the economic event (e.g. ``"FOMC"``, ``"CPI"``).

    Returns
    -------
    int
        1 for Tier 1 (FOMC, NFP, ECB), 2 for Tier 2 (CPI, PMI, Retail Sales,
        GDP), 0 for unknown events.
    """
    if event_name in TIER_1_EVENTS:
        tier = 1
    elif event_name in TIER_2_EVENTS:
        tier = 2
    else:
        tier = 0

    logger.debug(
        "event_tier_classified",
        event_name=event_name,
        tier=tier,
    )
    return tier


def get_surprise_threshold(tier: int) -> float:
    """Return the significance threshold for a given event tier.

    Parameters
    ----------
    tier:
        Event tier (1 or 2).

    Returns
    -------
    float
        Threshold in standard deviations. Tier 1 returns 0.75,
        Tier 2 returns 1.0. Unknown tiers return ``inf`` (never
        significant).
    """
    if tier == 1:
        return _TIER_1_THRESHOLD
    if tier == 2:
        return _TIER_2_THRESHOLD
    return math.inf


def is_significant_surprise(surprise: float, tier: int) -> bool:
    """Determine whether a surprise is statistically significant.

    Parameters
    ----------
    surprise:
        Standardized surprise value.
    tier:
        Event tier (1 or 2).

    Returns
    -------
    bool
        ``True`` if ``|surprise| > threshold`` for the given tier.
    """
    threshold = get_surprise_threshold(tier)
    significant = abs(surprise) > threshold

    logger.debug(
        "surprise_significance_checked",
        surprise=surprise,
        tier=tier,
        threshold=threshold,
        significant=significant,
    )
    return significant


def get_surprise_direction(surprise: float) -> str:
    """Return the direction of a surprise.

    Parameters
    ----------
    surprise:
        Standardized surprise value.

    Returns
    -------
    str
        ``"POSITIVE"`` if surprise >= 0, ``"NEGATIVE"`` otherwise.
    """
    return "POSITIVE" if surprise >= 0 else "NEGATIVE"


def calculate_historical_std(
    values: list[float],
    window: int = 20,
) -> float:
    """Compute the rolling standard deviation of historical surprises.

    Uses the last *window* values to compute a sample standard deviation.

    Parameters
    ----------
    values:
        Historical surprise values (chronological order).
    window:
        Number of recent values to include (default 20).

    Returns
    -------
    float
        Sample standard deviation of the most recent *window* values.

    Raises
    ------
    ValueError
        If there are fewer than 2 values available (need at least 2 for
        sample standard deviation).
    """
    subset = values[-window:]
    n = len(subset)

    if n < 2:
        raise ValueError(
            f"Need at least 2 values for std calculation, got {n}"
        )

    mean = sum(subset) / n
    variance = sum((x - mean) ** 2 for x in subset) / (n - 1)
    std = math.sqrt(variance)

    logger.debug(
        "historical_std_calculated",
        window=window,
        values_used=n,
        std=std,
    )
    return std
