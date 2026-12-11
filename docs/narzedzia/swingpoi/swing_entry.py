"""Wejście od razu po znaczniku swingu (styl ze zrzutów): swing high z absorpcją >= 700 BTC (H1 albo H4, zasady użytkownika) -> short na otwarciu następnej świecy,
stop za skrajnością świecy swingu + bufor 0,05%; swing low -> long. Cele 2–9R, ścieżka z M5, trzymanie maks. 72 h, ryzyko 0,15–2%. Każdy znacznik liczony osobno. Parametry ustalone przed uruchomieniem."""
import pickle, numpy as np
import m15_bt as mb, m15_trig as mt, tf_trig as tt
T, O, Hh, L, C, V = tt.load('5m'); n = len(T); HOLD = 864; BUF = 0.0005
def outcome(j0, d, ent, stop, risk, tp):
    tpp = ent + d * tp * risk; end = min(n, j0 + HOLD)
    for q in range(j0, end):
        if (L[q] <= stop) if d > 0 else (Hh[q] >= stop): px = min(O[q], stop) if d > 0 else max(O[q], stop); return d * (px - ent) / risk, q
        if (Hh[q] >= tpp) if d > 0 else (L[q] <= tpp): return float(tp), q
    q = end - 1; return d * (C[q] - ent) / risk, q
def collect(rmin=0.0015, rmax=0.02):
    rows = []
    for e in mt.EV:
        born, typ, bot, top, tf = e[0], e[1], e[2], e[3], e[4]; dur = (4 if tf == 'h4' else 1) * 3600000
        a = int(np.searchsorted(T, born - dur)); b = int(np.searchsorted(T, born))
        if b - a < 3 or b >= n - 1 or T[b] != born: continue
        d = -1 if typ == 'R' else 1; ext = Hh[a:b].max() if d < 0 else L[a:b].min(); ent = O[b]
        stop = ext * (1 + BUF) if d < 0 else ext * (1 - BUF); risk = (ent - stop) * d
        if risk <= 0 or risk / ent < rmin or risk / ent > rmax: continue
        r = dict(j=b, t=int(born), d=d, tf=1 if tf == 'h4' else 0, trend=1 if mb.up_trend(born) == (d > 0) else 0, risk=risk / ent, hour=int((born // 3600000) % 24))
        for tp in tt.TPS:
            g, q = outcome(b, d, ent, stop, risk, tp); r[f'g{tp}'] = g; r[f'h{tp}'] = q - b
        rows.append(r)
    return rows
if __name__ == '__main__':
    rows = collect(); pickle.dump(rows, open('swing_entry.pkl', 'wb'))
    for lab, sel in (('H1', [x for x in rows if x['tf'] == 0]), ('H4', [x for x in rows if x['tf'] == 1]), ('H1+H4', rows)): tt.report(sel, f'wejście po znaczniku swingu, {lab}')
