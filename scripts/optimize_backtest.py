"""Grid search for optimal backtest parameters per strategy.

Usage: python scripts/optimize_backtest.py [A|B|C|ALL]

Runs inside the apex container or locally with src/ on PYTHONPATH.
"""
from __future__ import annotations

import sys
import os
import json
import time

# Support running from repo root or /app in container
if os.path.isdir("/app/src"):
    sys.path.insert(0, "/app")
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
from datetime import date
from itertools import product

from src.backtest.engine import BacktestEngine
from src.backtest.cost_model import TransactionCostModel
from src.clients.yfinance_client import YFinanceClient


# ── Configuration ─────────────────────────────────────────────────
MIN_TRADES = 20           # Minimum trades for valid result
DEV_START = date(2010, 1, 1)
DEV_END = date(2021, 12, 31)
HOLDOUT_START = date(2022, 1, 1)
HOLDOUT_END = date(2025, 12, 31)
SPREAD_PIPS = 1.2         # Typical EUR/USD spread


def fetch_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch and split data into dev and holdout sets."""
    print("Fetching EUR/USD daily data 2010-2026...")
    yf = YFinanceClient()
    df = yf.fetch_candles("EUR_USD", "1d", count=50000, start="2010-01-01")
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    dev = df[
        (df["timestamp"].dt.date >= DEV_START)
        & (df["timestamp"].dt.date <= DEV_END)
    ].copy().reset_index(drop=True)

    holdout = df[
        (df["timestamp"].dt.date >= HOLDOUT_START)
        & (df["timestamp"].dt.date <= HOLDOUT_END)
    ].copy().reset_index(drop=True)

    print(f"Dev: {len(dev)} bars ({dev['timestamp'].min()} to {dev['timestamp'].max()})")
    print(f"Holdout: {len(holdout)} bars ({holdout['timestamp'].min()} to {holdout['timestamp'].max()})")
    return dev, holdout


def extract_arrays(df: pd.DataFrame):
    """Extract numpy arrays from DataFrame."""
    return (
        df["close"].astype(float).values,
        df["high"].astype(float).values,
        df["low"].astype(float).values,
        pd.to_datetime(df["timestamp"]).values,
    )


def evaluate_trades(trades: list[dict], label: str = "") -> dict:
    """Evaluate trade list with correct annualized Sharpe."""
    if not trades or len(trades) < 2:
        return {"sharpe": 0.0, "return": 0.0, "win_rate": 0.0, "trades": 0,
                "pf": 0.0, "max_dd": 0.0, "avg_pnl": 0.0, "rr": 0.0}

    pnls = [float(t["pnl"]) for t in trades]
    arr = np.array(pnls)
    n = len(pnls)
    mean_pnl = float(np.mean(arr))
    std_pnl = float(np.std(arr, ddof=1))

    # Correct annualization: use trades_per_year based on actual time span
    # For dev period (12 years), trades_per_year = n_trades / 12
    years = 12.0  # dev period
    trades_per_year = n / years
    sharpe = (mean_pnl / std_pnl) * np.sqrt(trades_per_year) if std_pnl > 0 else 0.0

    wins = sum(1 for p in pnls if p > 0)
    gross_p = sum(p for p in pnls if p > 0)
    gross_l = abs(sum(p for p in pnls if p < 0))
    pf = gross_p / gross_l if gross_l > 0 else 999.0

    cum = np.cumsum(arr)
    peak = np.maximum.accumulate(cum)
    max_dd = float(np.min(cum - peak))

    avg_win = gross_p / wins if wins > 0 else 0
    avg_loss = gross_l / (n - wins) if (n - wins) > 0 else 1
    rr = avg_win / avg_loss if avg_loss > 0 else 999.0

    return {
        "sharpe": round(sharpe, 4),
        "return": round(sum(pnls), 2),
        "win_rate": round(wins / n, 4),
        "trades": n,
        "pf": round(pf, 4),
        "max_dd": round(max_dd, 2),
        "avg_pnl": round(mean_pnl, 2),
        "rr": round(rr, 2),
    }


def evaluate_holdout(trades: list[dict]) -> dict:
    """Evaluate on holdout period (4 years)."""
    if not trades or len(trades) < 2:
        return {"sharpe": 0.0, "return": 0.0, "win_rate": 0.0, "trades": 0,
                "pf": 0.0, "max_dd": 0.0}

    pnls = [float(t["pnl"]) for t in trades]
    arr = np.array(pnls)
    n = len(pnls)
    mean_pnl = float(np.mean(arr))
    std_pnl = float(np.std(arr, ddof=1))

    years = 4.0  # holdout period
    trades_per_year = n / years
    sharpe = (mean_pnl / std_pnl) * np.sqrt(trades_per_year) if std_pnl > 0 else 0.0

    wins = sum(1 for p in pnls if p > 0)
    gross_p = sum(p for p in pnls if p > 0)
    gross_l = abs(sum(p for p in pnls if p < 0))
    pf = gross_p / gross_l if gross_l > 0 else 999.0

    cum = np.cumsum(arr)
    peak = np.maximum.accumulate(cum)
    max_dd = float(np.min(cum - peak))

    return {
        "sharpe": round(sharpe, 4),
        "return": round(sum(pnls), 2),
        "win_rate": round(wins / n, 4),
        "trades": n,
        "pf": round(pf, 4),
        "max_dd": round(max_dd, 2),
    }


# ── Simulation functions ──────────────────────────────────────────

def sim_trend(closes, highs, lows, n, adx, atr, don_h, don_l,
              adx_th, hold, sl_m, tp_m):
    """Simulate trend-following strategy."""
    trades = []
    start_idx = max(28, 1)
    i = start_idx
    while i < n - 1:
        if adx[i] < adx_th:
            i += 1
            continue
        direction = None
        if closes[i] >= don_h[i]:
            direction = "LONG"
        elif closes[i] <= don_l[i]:
            direction = "SHORT"
        if direction is None:
            i += 1
            continue

        entry = closes[i]
        cur_atr = max(atr[i], 0.0005)
        sl_d = sl_m * cur_atr
        tp_d = tp_m * cur_atr
        mh = min(hold, n - i - 1)
        exit_p = closes[min(i + mh, n - 1)]

        for j in range(i + 1, min(i + mh + 1, n)):
            if direction == "LONG":
                if lows[j] <= entry - sl_d:
                    exit_p = entry - sl_d; break
                if highs[j] >= entry + tp_d:
                    exit_p = entry + tp_d; break
            else:
                if highs[j] >= entry + sl_d:
                    exit_p = entry + sl_d; break
                if lows[j] <= entry - tp_d:
                    exit_p = entry - tp_d; break

        pnl = (exit_p - entry) / 0.0001 if direction == "LONG" else (entry - exit_p) / 0.0001
        pnl -= SPREAD_PIPS  # deduct spread
        trades.append({"pnl": pnl})
        i = min(i + mh + 1, n)
    return trades


def sim_meanrev(closes, highs, lows, n, adx, atr, rsi, bb_u, bb_m, bb_l,
                adx_max, rsi_lo, rsi_hi, hold, sl_m):
    """Simulate mean-reversion strategy."""
    trades = []
    i = 34
    while i < n - 1:
        if adx[i] >= adx_max:
            i += 1
            continue
        direction = None
        if closes[i] <= bb_l[i] and rsi[i] < rsi_lo:
            direction = "LONG"
        elif closes[i] >= bb_u[i] and rsi[i] > rsi_hi:
            direction = "SHORT"
        if direction is None:
            i += 1
            continue

        entry = closes[i]
        cur_atr = max(atr[i], 0.0005)
        sl_d = sl_m * cur_atr
        tp_target = bb_m[i]
        mh = min(hold, n - i - 1)
        exit_p = closes[min(i + mh, n - 1)]

        for j in range(i + 1, min(i + mh + 1, n)):
            if direction == "LONG":
                if lows[j] <= entry - sl_d:
                    exit_p = entry - sl_d; break
                if highs[j] >= tp_target:
                    exit_p = tp_target; break
            else:
                if highs[j] >= entry + sl_d:
                    exit_p = entry + sl_d; break
                if lows[j] <= tp_target:
                    exit_p = tp_target; break

        pnl = (exit_p - entry) / 0.0001 if direction == "LONG" else (entry - exit_p) / 0.0001
        pnl -= SPREAD_PIPS
        trades.append({"pnl": pnl})
        i = min(i + mh + 1, n)
    return trades


def sim_event(closes, highs, lows, n, atr, atr_range, move_th, hold, sl_m, tp_m):
    """Simulate event-driven strategy."""
    trades = []
    i = 20
    while i < n - 1:
        cur_atr = max(atr[i], 0.0005)
        daily_range = highs[i] - lows[i]
        if daily_range < atr_range * cur_atr:
            i += 1
            continue
        daily_move = closes[i] - closes[i - 1]
        if abs(daily_move) < move_th * cur_atr:
            i += 1
            continue

        direction = "LONG" if daily_move > 0 else "SHORT"
        entry = closes[i]
        sl_d = sl_m * cur_atr
        tp_d = tp_m * cur_atr
        mh = min(hold, n - i - 1)
        exit_p = closes[min(i + mh, n - 1)]

        for j in range(i + 1, min(i + mh + 1, n)):
            if direction == "LONG":
                if lows[j] <= entry - sl_d:
                    exit_p = entry - sl_d; break
                if highs[j] >= entry + tp_d:
                    exit_p = entry + tp_d; break
            else:
                if highs[j] >= entry + sl_d:
                    exit_p = entry + sl_d; break
                if lows[j] <= entry - tp_d:
                    exit_p = entry - tp_d; break

        pnl = (exit_p - entry) / 0.0001 if direction == "LONG" else (entry - exit_p) / 0.0001
        pnl -= SPREAD_PIPS
        trades.append({"pnl": pnl})
        i = min(i + mh + 1, n)
    return trades


# ── Optimization ──────────────────────────────────────────────────

def optimize_strategy_a(dev_df, holdout_df):
    """Find best trend-following parameters."""
    closes, highs, lows, ts = extract_arrays(dev_df)
    n = len(closes)
    BE = BacktestEngine

    adx = BE._calc_adx(highs, lows, closes, 14)
    atr = BE._calc_atr(highs, lows, closes, 14)

    # Precompute Donchian channels
    donchian_cache = {}
    for p in [10, 15, 20, 25, 30]:
        dh, dl = np.zeros(n), np.zeros(n)
        for i in range(p, n):
            dh[i] = np.max(highs[i - p:i])
            dl[i] = np.min(lows[i - p:i])
        donchian_cache[p] = (dh, dl)

    params_grid = list(product(
        [15, 18, 20, 22, 25, 28],     # adx_threshold
        [10, 15, 20, 25, 30],          # donchian_period
        [3, 5, 7, 10, 15],            # hold_bars
        [1.0, 1.5, 2.0, 2.5, 3.0],   # sl_mult
        [2.0, 3.0, 4.0, 5.0, 6.0],   # tp_mult
    ))

    print(f"Strategy A: Testing {len(params_grid)} combinations...")
    t0 = time.time()

    # Top N tracking
    top_results = []

    for adx_th, don_p, hold, sl_m, tp_m in params_grid:
        if tp_m <= sl_m:
            continue
        dh, dl = donchian_cache.get(don_p, donchian_cache[20])
        trades = sim_trend(closes, highs, lows, n, adx, atr, dh, dl,
                           adx_th, hold, sl_m, tp_m)

        if len(trades) >= MIN_TRADES:
            metrics = evaluate_trades(trades)
            # Score: Sharpe * sqrt(trades) * pf — rewards consistency + profitability
            score = metrics["sharpe"] * np.sqrt(metrics["trades"]) * min(metrics["pf"], 3.0)
            entry = {**metrics, "score": round(score, 2),
                     "adx": adx_th, "donchian": don_p, "hold": hold, "sl": sl_m, "tp": tp_m}
            top_results.append(entry)

    # Sort by score
    top_results.sort(key=lambda x: x["score"], reverse=True)
    elapsed = time.time() - t0
    print(f"Completed in {elapsed:.1f}s")

    # Print top 10
    print("\n--- Top 10 Strategy A ---")
    for i, r in enumerate(top_results[:10]):
        print(f"  #{i+1}: Sharpe={r['sharpe']:.2f} Return={r['return']:.0f} "
              f"WR={r['win_rate']:.1%} PF={r['pf']:.2f} Trades={r['trades']} "
              f"MaxDD={r['max_dd']:.0f} | ADX>{r['adx']} Don={r['donchian']} "
              f"Hold={r['hold']} SL={r['sl']}x TP={r['tp']}x")

    # Validate top 3 on holdout
    if top_results and holdout_df is not None and len(holdout_df) > 50:
        hc, hh, hl, hts = extract_arrays(holdout_df)
        hn = len(hc)
        h_adx = BE._calc_adx(hh, hl, hc, 14)
        h_atr = BE._calc_atr(hh, hl, hc, 14)

        h_donchian_cache = {}
        for p in [10, 15, 20, 25, 30]:
            dh, dl = np.zeros(hn), np.zeros(hn)
            for i in range(p, hn):
                dh[i] = np.max(hh[i - p:i])
                dl[i] = np.min(hl[i - p:i])
            h_donchian_cache[p] = (dh, dl)

        print("\n--- Holdout Validation (2022-2025) ---")
        for i, r in enumerate(top_results[:3]):
            dh, dl = h_donchian_cache.get(r["donchian"], h_donchian_cache[20])
            h_trades = sim_trend(hc, hh, hl, hn, h_adx, h_atr, dh, dl,
                                 r["adx"], r["hold"], r["sl"], r["tp"])
            h_metrics = evaluate_holdout(h_trades)
            print(f"  #{i+1}: Holdout Sharpe={h_metrics['sharpe']:.2f} "
                  f"Return={h_metrics['return']:.0f} Trades={h_metrics['trades']} "
                  f"WR={h_metrics['win_rate']:.1%} PF={h_metrics['pf']:.2f}")

    return top_results[:3] if top_results else []


def optimize_strategy_b(dev_df, holdout_df):
    """Find best mean-reversion parameters."""
    closes, highs, lows, ts = extract_arrays(dev_df)
    n = len(closes)
    BE = BacktestEngine

    adx = BE._calc_adx(highs, lows, closes, 14)
    atr = BE._calc_atr(highs, lows, closes, 14)
    rsi = BE._calc_rsi(closes, 14)

    bb_cache = {}
    for std in [1.5, 2.0, 2.5, 3.0]:
        bb_cache[std] = BE._calc_bollinger(closes, 20, std)

    params_grid = list(product(
        [20, 25, 28, 30, 35, 40],     # adx_max
        [20, 25, 30, 35, 40],          # rsi_low
        [60, 65, 70, 75, 80],          # rsi_high
        [1.5, 2.0, 2.5, 3.0],         # bb_std
        [3, 5, 7, 10, 15],            # hold
        [1.0, 1.5, 2.0, 2.5],         # sl_mult
    ))

    print(f"\nStrategy B: Testing {len(params_grid)} combinations...")
    t0 = time.time()

    top_results = []

    for adx_max, rsi_lo, rsi_hi, bb_std, hold, sl_m in params_grid:
        if rsi_lo >= rsi_hi:
            continue
        bb_u, bb_m, bb_l = bb_cache.get(bb_std, bb_cache[2.0])
        trades = sim_meanrev(closes, highs, lows, n, adx, atr, rsi,
                             bb_u, bb_m, bb_l, adx_max, rsi_lo, rsi_hi, hold, sl_m)

        if len(trades) >= MIN_TRADES:
            metrics = evaluate_trades(trades)
            score = metrics["sharpe"] * np.sqrt(metrics["trades"]) * min(metrics["pf"], 3.0)
            entry = {**metrics, "score": round(score, 2),
                     "adx_max": adx_max, "rsi_lo": rsi_lo, "rsi_hi": rsi_hi,
                     "bb_std": bb_std, "hold": hold, "sl": sl_m}
            top_results.append(entry)

    top_results.sort(key=lambda x: x["score"], reverse=True)
    elapsed = time.time() - t0
    print(f"Completed in {elapsed:.1f}s")

    print("\n--- Top 10 Strategy B ---")
    for i, r in enumerate(top_results[:10]):
        print(f"  #{i+1}: Sharpe={r['sharpe']:.2f} Return={r['return']:.0f} "
              f"WR={r['win_rate']:.1%} PF={r['pf']:.2f} Trades={r['trades']} "
              f"MaxDD={r['max_dd']:.0f} | ADX<{r['adx_max']} RSI={r['rsi_lo']}/{r['rsi_hi']} "
              f"BB={r['bb_std']} Hold={r['hold']} SL={r['sl']}x")

    # Holdout validation
    if top_results and holdout_df is not None and len(holdout_df) > 50:
        hc, hh, hl, hts = extract_arrays(holdout_df)
        hn = len(hc)
        h_adx = BE._calc_adx(hh, hl, hc, 14)
        h_atr = BE._calc_atr(hh, hl, hc, 14)
        h_rsi = BE._calc_rsi(hc, 14)
        h_bb_cache = {}
        for std in [1.5, 2.0, 2.5, 3.0]:
            h_bb_cache[std] = BE._calc_bollinger(hc, 20, std)

        print("\n--- Holdout Validation (2022-2025) ---")
        for i, r in enumerate(top_results[:3]):
            bb_u, bb_m, bb_l = h_bb_cache.get(r["bb_std"], h_bb_cache[2.0])
            h_trades = sim_meanrev(hc, hh, hl, hn, h_adx, h_atr, h_rsi,
                                   bb_u, bb_m, bb_l, r["adx_max"], r["rsi_lo"],
                                   r["rsi_hi"], r["hold"], r["sl"])
            h_metrics = evaluate_holdout(h_trades)
            print(f"  #{i+1}: Holdout Sharpe={h_metrics['sharpe']:.2f} "
                  f"Return={h_metrics['return']:.0f} Trades={h_metrics['trades']} "
                  f"WR={h_metrics['win_rate']:.1%} PF={h_metrics['pf']:.2f}")

    return top_results[:3] if top_results else []


def optimize_strategy_c(dev_df, holdout_df):
    """Find best event-driven parameters."""
    closes, highs, lows, ts = extract_arrays(dev_df)
    n = len(closes)
    BE = BacktestEngine

    atr = BE._calc_atr(highs, lows, closes, 14)

    params_grid = list(product(
        [0.5, 0.8, 1.0, 1.2, 1.5, 1.8, 2.0],  # atr_range
        [0.05, 0.1, 0.15, 0.2, 0.3, 0.5],       # move_threshold
        [1, 2, 3, 5, 7],                          # hold
        [0.5, 0.8, 1.0, 1.5, 2.0],               # sl_mult
        [1.5, 2.0, 3.0, 4.0, 5.0],               # tp_mult
    ))

    print(f"\nStrategy C: Testing {len(params_grid)} combinations...")
    t0 = time.time()

    top_results = []

    for atr_range, move_th, hold, sl_m, tp_m in params_grid:
        if tp_m <= sl_m:
            continue
        trades = sim_event(closes, highs, lows, n, atr, atr_range, move_th,
                           hold, sl_m, tp_m)

        if len(trades) >= MIN_TRADES:
            metrics = evaluate_trades(trades)
            score = metrics["sharpe"] * np.sqrt(metrics["trades"]) * min(metrics["pf"], 3.0)
            entry = {**metrics, "score": round(score, 2),
                     "atr_range": atr_range, "move_th": move_th,
                     "hold": hold, "sl": sl_m, "tp": tp_m}
            top_results.append(entry)

    top_results.sort(key=lambda x: x["score"], reverse=True)
    elapsed = time.time() - t0
    print(f"Completed in {elapsed:.1f}s")

    print("\n--- Top 10 Strategy C ---")
    for i, r in enumerate(top_results[:10]):
        print(f"  #{i+1}: Sharpe={r['sharpe']:.2f} Return={r['return']:.0f} "
              f"WR={r['win_rate']:.1%} PF={r['pf']:.2f} Trades={r['trades']} "
              f"MaxDD={r['max_dd']:.0f} | Range>{r['atr_range']}x Move>{r['move_th']}x "
              f"Hold={r['hold']} SL={r['sl']}x TP={r['tp']}x")

    # Holdout validation
    if top_results and holdout_df is not None and len(holdout_df) > 50:
        hc, hh, hl, hts = extract_arrays(holdout_df)
        hn = len(hc)
        h_atr = BE._calc_atr(hh, hl, hc, 14)

        print("\n--- Holdout Validation (2022-2025) ---")
        for i, r in enumerate(top_results[:3]):
            h_trades = sim_event(hc, hh, hl, hn, h_atr, r["atr_range"],
                                 r["move_th"], r["hold"], r["sl"], r["tp"])
            h_metrics = evaluate_holdout(h_trades)
            print(f"  #{i+1}: Holdout Sharpe={h_metrics['sharpe']:.2f} "
                  f"Return={h_metrics['return']:.0f} Trades={h_metrics['trades']} "
                  f"WR={h_metrics['win_rate']:.1%} PF={h_metrics['pf']:.2f}")

    return top_results[:3] if top_results else []


# ── Main ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    strategy = sys.argv[1].upper() if len(sys.argv) > 1 else "ALL"
    dev_df, holdout_df = fetch_data()

    results = {}

    if strategy in ("A", "ALL"):
        print("\n" + "=" * 70)
        print("STRATEGY A: Trend-Following (Donchian + ADX)")
        print("=" * 70)
        results["A"] = optimize_strategy_a(dev_df, holdout_df)

    if strategy in ("B", "ALL"):
        print("\n" + "=" * 70)
        print("STRATEGY B: Mean-Reversion (BB + RSI)")
        print("=" * 70)
        results["B"] = optimize_strategy_b(dev_df, holdout_df)

    if strategy in ("C", "ALL"):
        print("\n" + "=" * 70)
        print("STRATEGY C: Event-Driven (Volatility Breakout)")
        print("=" * 70)
        results["C"] = optimize_strategy_c(dev_df, holdout_df)

    # Final summary
    print("\n" + "=" * 70)
    print("FINAL OPTIMIZATION RESULTS")
    print("=" * 70)
    for strat, top in results.items():
        if top:
            best = top[0]
            print(f"\nStrategy {strat} (Best):")
            print(f"  Sharpe: {best['sharpe']:.2f}")
            print(f"  Return: {best['return']:.0f} pips")
            print(f"  Win Rate: {best['win_rate']:.1%}")
            print(f"  Profit Factor: {best['pf']:.2f}")
            print(f"  Trades: {best['trades']}")
            print(f"  Max DD: {best['max_dd']:.0f} pips")
            print(f"  R:R: {best['rr']:.2f}")
            # Print params
            param_keys = [k for k in best if k not in
                          ("sharpe", "return", "win_rate", "trades", "pf", "max_dd",
                           "avg_pnl", "rr", "score")]
            params = {k: best[k] for k in param_keys}
            print(f"  Params: {params}")

    # Save results
    output_file = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "optimization_results.json")
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nResults saved to {output_file}")
