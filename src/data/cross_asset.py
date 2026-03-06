"""Cross-asset signal calculators."""
from __future__ import annotations

import numpy as np
import structlog

logger = structlog.get_logger(__name__)

def calculate_vrp(implied_vol: float, realized_vol: float,
                  historical_vrps: list[float], lookback: int = 252) -> dict:
    """Calculate Variance Risk Premium and its z-score.

    VRP = implied_vol - realized_vol
    Z-score standardized against trailing 1-year distribution.
    """
    vrp = implied_vol - realized_vol

    if len(historical_vrps) >= 2:
        mean = np.mean(historical_vrps[-lookback:])
        std = np.std(historical_vrps[-lookback:], ddof=1)
        zscore = (vrp - mean) / std if std > 0 else 0.0
    else:
        zscore = 0.0

    return {
        "vrp": vrp,
        "vrp_zscore": zscore,
        "implied_vol": implied_vol,
        "realized_vol": realized_vol,
    }

def month_end_flow_signal(sp500_return_mtd: float, stoxx600_return_mtd: float,
                          business_days_to_month_end: int) -> dict:
    """Calculate month-end rebalancing flow signal.

    When US equities outperform EU, pension funds sell USD/buy EUR at month-end.
    Signal is strongest in last 5 business days.
    """
    perf_diff = sp500_return_mtd - stoxx600_return_mtd

    # Signal strength: magnitude of differential * proximity to month-end
    if business_days_to_month_end <= 5:
        proximity_weight = 1.0 - (business_days_to_month_end / 10.0)
    else:
        proximity_weight = 0.1

    # Positive diff (US outperforms) → EUR positive (sell USD, buy EUR)
    flow_signal = np.clip(perf_diff * proximity_weight * 10.0, -1.0, 1.0)

    return {
        "sp500_return_mtd": sp500_return_mtd,
        "stoxx600_return_mtd": stoxx600_return_mtd,
        "performance_diff": perf_diff,
        "flow_signal": flow_signal,
        "business_days_to_month_end": business_days_to_month_end,
    }

def em_fx_stress_composite(usd_mxn_change: float, usd_zar_change: float,
                           usd_try_change: float,
                           historical_changes: dict[str, list[float]]) -> dict:
    """Calculate EM FX stress composite.

    Average z-score of USD/MXN, USD/ZAR, USD/TRY daily changes.
    Stress flag: composite_zscore > 1.5
    """
    def zscore(value: float, history: list[float]) -> float:
        if len(history) < 2:
            return 0.0
        mean = np.mean(history)
        std = np.std(history, ddof=1)
        return (value - mean) / std if std > 0 else 0.0

    z_mxn = zscore(usd_mxn_change, historical_changes.get("USD_MXN", []))
    z_zar = zscore(usd_zar_change, historical_changes.get("USD_ZAR", []))
    z_try = zscore(usd_try_change, historical_changes.get("USD_TRY", []))

    composite = (z_mxn + z_zar + z_try) / 3.0

    return {
        "usd_mxn_change_1d": usd_mxn_change,
        "usd_zar_change_1d": usd_zar_change,
        "usd_try_change_1d": usd_try_change,
        "composite_zscore": composite,
        "stress_flag": composite > 1.5,
    }
