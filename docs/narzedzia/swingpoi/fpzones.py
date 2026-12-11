"""Strefy POI i swingi z PRAWDZIWĄ absorpcją z footprintu BTC (bid = sprzedaż agresora po bidzie, ask = kupno agresora po aska).
Źródło: świeca z RV>=2; strefa dolna/górna wg reguły knota (>10% zakresu, inaczej 25% zakresu); absorpcja = wolumen po bidzie w strefie dolnej / po asku w górnej;
wygrywa większa absorpcja po przekroczeniu progu; remis pomijany."""
import os, pickle, numpy as np
from zones import *
BIN = 5.0
FP = pickle.load(open(os.environ.get('FP_CACHE', 'fp_btc.pkl'), 'rb'))
def absorb(t0, k, lo, hi):
    """(bid w [lo,hi], ask w [lo,hi], czy dane kompletne) dla k godzin od t0"""
    bid = ask = 0.0
    for j in range(k):
        f = FP.get(int(t0) + j * H)
        if not f or 'miss' in f: return None
        m = (f['bins'] * BIN + BIN / 2 >= lo) & (f['bins'] * BIN + BIN / 2 <= hi)
        bid += float(f['bid'][m].sum()); ask += float(f['ask'][m].sum())
    return bid, ask
def side_real(s, i, k, thr, mode='abs'):
    """strona źródła z prawdziwej absorpcji; thr = minimalna absorpcja w BTC (mode 'abs') albo udział w wolumenie świecy (mode 'share')"""
    z = wick_zones(s, i)
    if not z: return None
    low, up, r = z
    a_low = absorb(s['t'][i], k, *low); a_up = absorb(s['t'][i], k, *up)
    if a_low is None or a_up is None: return None
    bl, au = a_low[0], a_up[1]                    # bid w dolnej, ask w górnej
    tot = sum(float(FP[int(s['t'][i]) + j * H]['bid'].sum() + FP[int(s['t'][i]) + j * H]['ask'].sum()) for j in range(k))   # wolumen świecy z footprintu (spójny z absorpcją)
    ref = tot if mode == 'share' else 1.0
    ql, qu = bl >= thr * ref, au >= thr * ref
    if ql and qu:
        if abs(bl - au) < 1e-9: return None
        return ('low', low, bl) if bl > au else ('high', up, au)
    if ql: return ('low', low, bl)
    if qu: return ('high', up, au)
    return None
def poi_events_real(s, rvv, k, thr, mode, rv_min=2.0, confirm=3):
    ev = []; n = len(s['t']); dur = k * H
    for i in range(20, n - confirm):
        if not (rvv[i] >= rv_min): continue
        sd = side_real(s, i, k, thr, mode)
        if not sd: continue
        side, (zb, zt), _ = sd
        for kk in range(i + 1, i + 1 + confirm):
            if side == 'low' and s['c'][kk] > s['h'][i]:
                ev.append((s['t'][kk] + dur, 'G', zb, zt, i, float(rvv[i]))); break
            if side == 'high' and s['c'][kk] < s['l'][i]:
                ev.append((s['t'][kk] + dur, 'R', zb, zt, i, float(rvv[i]))); break
    return ev
def swing_events_real(s4, rv4, thr, mode, w=3):
    """swingi H4 wg wskaźnika: fraktal (w=3) z RV>=2 i prawdziwą absorpcją (low: bid w dolnej strefie; high: ask w górnej); strefa = strefa absorpcji świecy swingu"""
    ev = []; n = len(s4['t']); h, l = s4['h'], s4['l']
    for j in range(w, n - w):
        if not (rv4[j] >= 2.0): continue
        is_hi = h[j] > max(h[j - w:j].max(), h[j + 1:j + w + 1].max()); is_lo = l[j] < min(l[j - w:j].min(), l[j + 1:j + w + 1].min())
        if not (is_hi or is_lo): continue
        sd = side_real(s4, j, 4, thr, mode)
        if not sd: continue
        side, (zb, zt), _ = sd; t_av = s4['t'][j + w] + 4 * H
        if side == 'low' and is_lo: ev.append((t_av, 'G', zb, zt, j, True))
        if side == 'high' and is_hi: ev.append((t_av, 'R', zb, zt, j, True))
    return ev
