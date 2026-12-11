"""Prosta strategia z reguły z pierwszej połowy: short po zdarzeniu 4H >= 15% z dużym wzrostem OI. Koszty, stop, mediana, koncentracja."""
import json, sys, numpy as np
from events import build, H
from chd_oi import load
from analysis import prep, clustered
TH = 0.15; COST = 0.0072; LEV = 5
c4h = json.load(open('c4h.json')); c = load(); rows = prep(TH, c)
rows.sort(key=lambda e: e['t0'])
def trade(e, k, stop):
    bars = c4h[e['sym']]; i = e['i']; ent = bars[i + 1][1]; lvl = ent * (1 + stop) if stop else None
    for j in range(i + 1, i + 1 + k):
        t, o, h, l, cl = bars[j]
        if lvl and o >= lvl: return -(o / ent - 1)                  # luka powyżej stopu
        if lvl and h >= lvl: return -stop
    return -(bars[i + k][4] / ent - 1)                              # short: zysk = spadek ceny
def summarize(rr, label, k, stop):
    if len(rr) < 10: print(f'  {label}: N={len(rr)} za mało'); return
    r = np.array([trade(e, k, stop) for e in rr]) - COST
    _, se = clustered(r * 100, np.ones((len(r), 1)), np.array([e['day'] for e in rr]))
    srt = np.sort(r); trim = srt[int(len(r) * .05): len(r) - int(len(r) * .05)].mean()
    print(f'  {label:10} N={len(r):4} śr {r.mean()*100:+6.2f}% (t {r.mean()*100/se[0]:+4.1f}) mediana {np.median(r)*100:+6.2f}% przycięta5% {trim*100:+6.2f}% wygr {np.mean(r>0)*100:4.0f}%  x{LEV}: {r.mean()*LEV*100:+6.1f}% marginu  symboli {len({e["sym"] for e in rr})}')
half = len(rows) // 2
for nm, d in (('POMPY + wysoki OI', 1), ('ZRZUTY + wysoki OI', -1)):
    grp = [e for e in rows if e['dir'] == d]; h = len(grp) // 2
    thr = np.quantile([e['oi'] for e in grp[:h]], 2 / 3)
    sel = [e for e in grp if e['oi'] >= thr]
    print(f'\n{nm}: próg OI ≥ {thr*100:+.1f}% (tercyl z 1. połowy), wybranych {len(sel)} z {len(grp)}')
    t_mid = grp[h]['t0']
    for stop in (None, 0.10):
        for k in (3, 6, 12):
            print(f' wyjście po {k*4}h, stop {"brak" if not stop else "10%"}:')
            summarize(sel, 'całość', k, stop)
            summarize([e for e in sel if e['t0'] < t_mid], '1. połowa', k, stop)
            summarize([e for e in sel if e['t0'] >= t_mid], '2. połowa', k, stop)
# bazowo: wszystkie pompy, bez filtra OI
grp = [e for e in rows if e['dir'] == 1]
print('\nBAZA: wszystkie pompy z kompletem OI, short, wyjście po 24h, stop 10%'); summarize(grp, 'wszystkie', 6, 0.10)
