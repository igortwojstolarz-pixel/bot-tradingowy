"""Swing + POI wg opisu wskaźników (RV>=2 vs 20 świec, knot >10% zakresu albo 25% zakresu, potwierdzenie w 3 świecach, łączenie stref ×n)
oraz fraktalowe swingi H4 (Wąż v4). Absorpcja bid/ask jest NIEDOSTĘPNA ze świec – zastępnik: wolumen × udział strefy w zakresie świecy."""
import numpy as np
H = 3600_000
def arrays(rows):
    a = np.array(rows, float)
    return dict(t=a[:, 0].astype(np.int64), o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4], v=a[:, 5])
def resample(s, k):
    key = s['t'] // (k * H); out = {x: [] for x in 'tohlcv'}
    for kk in np.unique(key):
        m = np.where(key == kk)[0]
        if len(m) != k: continue
        out['t'].append(kk * k * H); out['o'].append(s['o'][m[0]]); out['h'].append(s['h'][m].max()); out['l'].append(s['l'][m].min())
        out['c'].append(s['c'][m[-1]]); out['v'].append(s['v'][m].sum())
    return {x: np.array(v) for x, v in out.items()}
def rv(s, n=20):
    v = s['v']; out = np.full(len(v), np.nan)
    cs = np.concatenate([[0], np.cumsum(v)])
    for i in range(n, len(v)):
        m = (cs[i] - cs[i - n]) / n
        out[i] = v[i] / m if m > 0 else np.nan
    return out
def wick_zones(s, i):
    """(dolna strefa, górna strefa) wg reguły: knot > 10% zakresu, inaczej 25% zakresu"""
    o, h, l, c = s['o'][i], s['h'][i], s['l'][i], s['c'][i]; r = h - l
    if r <= 0: return None
    lw, uw = min(o, c) - l, h - max(o, c)
    low = (l, min(o, c)) if lw > 0.10 * r else (l, l + 0.25 * r)
    up = (max(o, c), h) if uw > 0.10 * r else (h - 0.25 * r, h)
    return low, up, r
def side_of(s, i, vol):
    """strona źródła wg zastępnika absorpcji; None przy remisie"""
    z = wick_zones(s, i)
    if not z: return None
    low, up, r = z
    al, au = vol * (low[1] - low[0]) / r, vol * (up[1] - up[0]) / r
    if abs(al - au) < 1e-12 * max(al, au, 1): return None
    return ('low', low, al) if al > au else ('high', up, au)
def poi_events(s, rvv, rv_min=2.0, confirm=3):
    """zdarzenia stref POI: (czas dostępności, typ 'G'/'R', bot, top, indeks źródła)"""
    ev = []; n = len(s['t'])
    for i in range(20, n - confirm):
        if not (rvv[i] >= rv_min): continue
        sd = side_of(s, i, s['v'][i])
        if not sd: continue
        side, (zb, zt), _ = sd
        for k in range(i + 1, i + 1 + confirm):
            if side == 'low' and s['c'][k] > s['h'][i]:
                ev.append((s['t'][k] + (s['t'][1] - s['t'][0]), 'G', zb, zt, i, float(rvv[i]))); break
            if side == 'high' and s['c'][k] < s['l'][i]:
                ev.append((s['t'][k] + (s['t'][1] - s['t'][0]), 'R', zb, zt, i, float(rvv[i]))); break
    return ev
def fractal_events(s4, rv4, w=3):
    """swingi fraktalowe H4 (Wąż v4): strefa = knot świecy swingu; dostępne po w kolejnych zamkniętych świecach"""
    ev = []; n = len(s4['t']); h, l = s4['h'], s4['l']
    for j in range(w, n - w):
        t_av = s4['t'][j + w] + 4 * H
        o, c = s4['o'][j], s4['c'][j]; rvf = bool(rv4[j] >= 2.0)
        if h[j] > max(h[j - w:j].max(), h[j + 1:j + w + 1].max()): ev.append((t_av, 'R', max(o, c), h[j], j, rvf))
        if l[j] < min(l[j - w:j].min(), l[j + 1:j + w + 1].min()): ev.append((t_av, 'G', l[j], min(o, c), j, rvf))
    return ev
