import json, numpy as np
from events import H
from chd_oi import key
from analysis import clustered
COST = 0.0072
_c4h = None
def c4h():
    global _c4h
    if _c4h is None: _c4h = json.load(open('c4h.json'))
    return _c4h
def prep_events(ev, c):
    rows = []
    for e in ev:
        t0 = e['t0']; a = c.get(key(e['sym'], t0 - H)); b = c.get(key(e['sym'], t0 + 3 * H))
        if not a or not b or 'miss' in a or 'miss' in b: continue
        if a['t1'] < t0 - 120_000 or b['t1'] < t0 + 4 * H - 120_000 or a['oi1'] <= 0: continue
        e = dict(e); e['oi'] = b['oi1'] / a['oi1'] - 1; e['day'] = t0 // (24 * H); rows.append(e)
    return rows
def trade(e, k, stop, side):
    """side=-1 short, +1 long; wejście na otwarciu świecy po zdarzeniu; wynik w ułamku ceny, bez kosztów"""
    bars = c4h()[e['sym']]; i = e['i']; ent = bars[i + 1][1]
    lvl = (ent * (1 - side * stop)) if stop else None          # long: stop poniżej, short: powyżej
    for j in range(i + 1, i + 1 + k):
        t, o, h, l, cl = bars[j]
        if lvl:
            if side < 0 and o >= lvl: return -(o / ent - 1)
            if side > 0 and o <= lvl: return (o / ent - 1)
            if side < 0 and h >= lvl: return -stop
            if side > 0 and l <= lvl: return -stop
    return side * (bars[i + k][4] / ent - 1)
def stats(rr, k, stop, side):
    if len(rr) < 8: return None
    r = np.array([trade(e, k, stop, side) for e in rr]) - COST
    _, se = clustered(r * 100, np.ones((len(r), 1)), np.array([e['day'] for e in rr]))
    return dict(n=len(r), mean=r.mean() * 100, t=r.mean() * 100 / se[0], med=np.median(r) * 100, win=np.mean(r > 0) * 100)
def split(rr):
    rr = sorted(rr, key=lambda e: e['t0']); h = len(rr) // 2
    return rr[:h], rr[h:]
def fmt(s):
    return '   -   ' if not s else f"N{s['n']:4d} {s['mean']:+5.2f}% t{s['t']:+4.1f}"
