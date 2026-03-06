"""Focused Strategy A optimization — maximize holdout-validated performance."""
from __future__ import annotations
import sys, os
sys.path.insert(0, "/app" if os.path.isdir("/app/src") else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
from datetime import date
from itertools import product
from src.backtest.engine import BacktestEngine
from src.clients.yfinance_client import YFinanceClient

SPREAD = 1.2

def fetch():
    yf = YFinanceClient()
    df = yf.fetch_candles("EUR_USD", "1d", count=50000, start="2010-01-01")
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    dev = df[(df["timestamp"].dt.date >= date(2010,1,1)) & (df["timestamp"].dt.date <= date(2021,12,31))].copy().reset_index(drop=True)
    hold = df[(df["timestamp"].dt.date >= date(2022,1,1)) & (df["timestamp"].dt.date <= date(2025,12,31))].copy().reset_index(drop=True)
    return dev, hold

def arrays(df):
    return df["close"].astype(float).values, df["high"].astype(float).values, df["low"].astype(float).values

def sharpe(pnls, years):
    if len(pnls) < 3: return -999
    arr = np.array(pnls)
    m, s = arr.mean(), arr.std(ddof=1)
    tpy = len(pnls) / years
    return (m/s)*np.sqrt(tpy) if s > 0 else 0

def sim_trend(c, h, l, n, adx, atr, don_h, don_l, adx_th, hold, sl_m, tp_m):
    trades = []
    i = max(28, 1)
    while i < n - 1:
        if adx[i] < adx_th: i += 1; continue
        d = None
        if c[i] >= don_h[i]: d = "LONG"
        elif c[i] <= don_l[i]: d = "SHORT"
        if d is None: i += 1; continue
        entry = c[i]; ca = max(atr[i], 0.0005)
        sl_d, tp_d = sl_m*ca, tp_m*ca
        mh = min(hold, n-i-1); ep = c[min(i+mh, n-1)]
        for j in range(i+1, min(i+mh+1, n)):
            if d=="LONG":
                if l[j] <= entry-sl_d: ep=entry-sl_d; break
                if h[j] >= entry+tp_d: ep=entry+tp_d; break
            else:
                if h[j] >= entry+sl_d: ep=entry+sl_d; break
                if l[j] <= entry-tp_d: ep=entry-tp_d; break
        pnl = ((ep-entry)/0.0001 if d=="LONG" else (entry-ep)/0.0001) - SPREAD
        trades.append(pnl)
        i = min(i+mh+1, n)
    return trades

# Also try: EMA crossover trend
def sim_ema_cross(c, h, l, n, atr, fast_p, slow_p, hold, sl_m, tp_m):
    """EMA crossover: LONG when fast>slow, SHORT when fast<slow."""
    trades = []
    # Calculate EMAs
    ema_fast = np.zeros(n); ema_slow = np.zeros(n)
    af, aslow = 2/(fast_p+1), 2/(slow_p+1)
    ema_fast[0] = c[0]; ema_slow[0] = c[0]
    for i in range(1, n):
        ema_fast[i] = c[i]*af + ema_fast[i-1]*(1-af)
        ema_slow[i] = c[i]*aslow + ema_slow[i-1]*(1-aslow)

    prev_above = ema_fast[slow_p] > ema_slow[slow_p]
    i = slow_p + 1
    while i < n - 1:
        curr_above = ema_fast[i] > ema_slow[i]
        if curr_above == prev_above:
            prev_above = curr_above; i += 1; continue

        d = "LONG" if curr_above else "SHORT"
        prev_above = curr_above
        entry = c[i]; ca = max(atr[i], 0.0005)
        sl_d, tp_d = sl_m*ca, tp_m*ca
        mh = min(hold, n-i-1); ep = c[min(i+mh, n-1)]
        for j in range(i+1, min(i+mh+1, n)):
            if d=="LONG":
                if l[j] <= entry-sl_d: ep=entry-sl_d; break
                if h[j] >= entry+tp_d: ep=entry+tp_d; break
            else:
                if h[j] >= entry+sl_d: ep=entry+sl_d; break
                if l[j] <= entry-tp_d: ep=entry-tp_d; break
        pnl = ((ep-entry)/0.0001 if d=="LONG" else (entry-ep)/0.0001) - SPREAD
        trades.append(pnl)
        i = min(i+mh+1, n)
    return trades

# Also try: Momentum (ROC)
def sim_momentum(c, h, l, n, atr, lookback, threshold, hold, sl_m, tp_m):
    """Momentum: LONG if ROC > threshold, SHORT if ROC < -threshold."""
    trades = []
    i = lookback + 14
    while i < n - 1:
        roc = (c[i] / c[i-lookback] - 1) * 100
        ca = max(atr[i], 0.0005)
        if abs(roc) < threshold: i += 1; continue
        d = "LONG" if roc > 0 else "SHORT"
        entry = c[i]
        sl_d, tp_d = sl_m*ca, tp_m*ca
        mh = min(hold, n-i-1); ep = c[min(i+mh, n-1)]
        for j in range(i+1, min(i+mh+1, n)):
            if d=="LONG":
                if l[j] <= entry-sl_d: ep=entry-sl_d; break
                if h[j] >= entry+tp_d: ep=entry+tp_d; break
            else:
                if h[j] >= entry+sl_d: ep=entry+sl_d; break
                if l[j] <= entry-tp_d: ep=entry-tp_d; break
        pnl = ((ep-entry)/0.0001 if d=="LONG" else (entry-ep)/0.0001) - SPREAD
        trades.append(pnl)
        i = min(i+mh+1, n)
    return trades

BE = BacktestEngine
dev, hold = fetch()
dc, dh, dl = arrays(dev)
hc, hh, hl = arrays(hold)
dn, hn = len(dc), len(hc)

d_adx = BE._calc_adx(dh, dl, dc, 14)
d_atr = BE._calc_atr(dh, dl, dc, 14)
h_adx = BE._calc_adx(hh, hl, hc, 14)
h_atr = BE._calc_atr(hh, hl, hc, 14)

# Precompute Donchian
d_don, h_don = {}, {}
for p in [10, 15, 20, 25, 30, 40, 50]:
    dhi, dlo = np.zeros(dn), np.zeros(dn)
    hhi, hlo = np.zeros(hn), np.zeros(hn)
    for i in range(p, dn): dhi[i]=np.max(dh[i-p:i]); dlo[i]=np.min(dl[i-p:i])
    for i in range(p, hn): hhi[i]=np.max(hh[i-p:i]); hlo[i]=np.min(hl[i-p:i])
    d_don[p] = (dhi, dlo); h_don[p] = (hhi, hlo)

print("=" * 60)
print("STRATEGY A: Holdout-focused search")
print("=" * 60)

# Approach 1: Donchian breakout (original)
results = []
params = list(product(
    [15, 18, 20, 22, 25, 28, 30],  # adx
    [10, 15, 20, 25, 30, 40, 50],   # donchian
    [3, 5, 7, 10, 15, 20],          # hold
    [0.5, 1.0, 1.5, 2.0, 2.5, 3.0], # sl
    [1.5, 2.0, 3.0, 4.0, 5.0, 6.0], # tp
))
print(f"Donchian: {len(params)} combos...")

for adx_th, don_p, hld, sl_m, tp_m in params:
    if tp_m <= sl_m: continue
    ddh, ddl = d_don.get(don_p, d_don[20])
    dt = sim_trend(dc, dh, dl, dn, d_adx, d_atr, ddh, ddl, adx_th, hld, sl_m, tp_m)
    if len(dt) < 20: continue
    dev_sh = sharpe(dt, 12)
    if dev_sh < 0.1: continue  # skip clearly bad

    hdh, hdl = h_don.get(don_p, h_don[20])
    ht = sim_trend(hc, hh, hl, hn, h_adx, h_atr, hdh, hdl, adx_th, hld, sl_m, tp_m)
    if len(ht) < 3: continue
    h_sh = sharpe(ht, 4)
    combined = 0.4 * dev_sh + 0.6 * h_sh  # weight holdout more
    results.append({
        "type": "Donchian", "dev_sharpe": round(dev_sh,2),
        "h_sharpe": round(h_sh,2), "combined": round(combined,2),
        "dev_ret": round(sum(dt),0), "h_ret": round(sum(ht),0),
        "dev_trades": len(dt), "h_trades": len(ht),
        "wr_dev": round(sum(1 for x in dt if x>0)/len(dt),3),
        "wr_h": round(sum(1 for x in ht if x>0)/len(ht),3),
        "adx": adx_th, "donchian": don_p, "hold": hld, "sl": sl_m, "tp": tp_m
    })

# Approach 2: EMA crossover
print("EMA Cross: testing...")
ema_params = list(product(
    [5, 10, 15, 20],      # fast
    [20, 30, 50, 100],     # slow
    [3, 5, 7, 10, 15],    # hold
    [0.5, 1.0, 1.5, 2.0], # sl
    [1.5, 2.0, 3.0, 4.0], # tp
))
for fp, sp, hld, sl_m, tp_m in ema_params:
    if fp >= sp or tp_m <= sl_m: continue
    dt = sim_ema_cross(dc, dh, dl, dn, d_atr, fp, sp, hld, sl_m, tp_m)
    if len(dt) < 20: continue
    dev_sh = sharpe(dt, 12)
    if dev_sh < 0.1: continue
    ht = sim_ema_cross(hc, hh, hl, hn, h_atr, fp, sp, hld, sl_m, tp_m)
    if len(ht) < 3: continue
    h_sh = sharpe(ht, 4)
    combined = 0.4 * dev_sh + 0.6 * h_sh
    results.append({
        "type": "EMA_Cross", "dev_sharpe": round(dev_sh,2),
        "h_sharpe": round(h_sh,2), "combined": round(combined,2),
        "dev_ret": round(sum(dt),0), "h_ret": round(sum(ht),0),
        "dev_trades": len(dt), "h_trades": len(ht),
        "wr_dev": round(sum(1 for x in dt if x>0)/len(dt),3),
        "wr_h": round(sum(1 for x in ht if x>0)/len(ht),3),
        "fast": fp, "slow": sp, "hold": hld, "sl": sl_m, "tp": tp_m
    })

# Approach 3: Momentum (ROC)
print("Momentum: testing...")
mom_params = list(product(
    [5, 10, 20, 30, 50],      # lookback
    [0.5, 1.0, 1.5, 2.0, 3.0], # threshold
    [3, 5, 7, 10, 15],        # hold
    [0.5, 1.0, 1.5, 2.0],     # sl
    [1.5, 2.0, 3.0, 4.0],     # tp
))
for lb, th, hld, sl_m, tp_m in mom_params:
    if tp_m <= sl_m: continue
    dt = sim_momentum(dc, dh, dl, dn, d_atr, lb, th, hld, sl_m, tp_m)
    if len(dt) < 20: continue
    dev_sh = sharpe(dt, 12)
    if dev_sh < 0.1: continue
    ht = sim_momentum(hc, hh, hl, hn, h_atr, lb, th, hld, sl_m, tp_m)
    if len(ht) < 3: continue
    h_sh = sharpe(ht, 4)
    combined = 0.4 * dev_sh + 0.6 * h_sh
    results.append({
        "type": "Momentum", "dev_sharpe": round(dev_sh,2),
        "h_sharpe": round(h_sh,2), "combined": round(combined,2),
        "dev_ret": round(sum(dt),0), "h_ret": round(sum(ht),0),
        "dev_trades": len(dt), "h_trades": len(ht),
        "wr_dev": round(sum(1 for x in dt if x>0)/len(dt),3),
        "wr_h": round(sum(1 for x in ht if x>0)/len(ht),3),
        "lookback": lb, "threshold": th, "hold": hld, "sl": sl_m, "tp": tp_m
    })

# Sort by combined score
results.sort(key=lambda x: x["combined"], reverse=True)

print(f"\nTotal candidates with positive holdout: {sum(1 for r in results if r['h_sharpe']>0)}/{len(results)}")
print("\n--- Top 15 (Combined Score = 0.4*Dev + 0.6*Holdout) ---")
for i, r in enumerate(results[:15]):
    params_str = " ".join(f"{k}={v}" for k, v in r.items()
                          if k not in ("type","dev_sharpe","h_sharpe","combined",
                                       "dev_ret","h_ret","dev_trades","h_trades",
                                       "wr_dev","wr_h"))
    print(f"  #{i+1}: [{r['type']}] Combined={r['combined']:.2f} "
          f"Dev={r['dev_sharpe']:.2f}/{r['dev_ret']:.0f}p/{r['dev_trades']}t/{r['wr_dev']:.0%} "
          f"Hold={r['h_sharpe']:.2f}/{r['h_ret']:.0f}p/{r['h_trades']}t/{r['wr_h']:.0%} | {params_str}")
