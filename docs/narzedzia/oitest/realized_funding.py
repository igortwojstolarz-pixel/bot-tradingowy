import os
"""Realizowany funding w czasie trzymania shorta (Bitget history-fund-rate, ok. 90 dni wstecz)."""
import sys, time, json, numpy as np, bisect
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from concurrent.futures import ThreadPoolExecutor
from nlbot.exchanges import get_exchange, RateLimiter
from events import build, H
from chd_oi import load as load_oi
from common import *
import chd_fund
ex = get_exchange('bitget'); ex.lim = RateLimiter(8)
now = int(time.time() * 1000); since = now - 88 * 86400000
rows = [e for e in prep_events(build(0.15), load_oi()) if e['dir'] > 0 and e['oi'] >= 0.15 and e['t0'] >= since]
syms = sorted({e['sym'] for e in rows}); print('zdarzeń w ostatnich ~88 dniach', len(rows), 'symboli', len(syms), flush=True)
def one(s):
    try: return s, ex.funding_history(s, since - 86400000)
    except Exception as e: return s, 'ERR'
fh = {}
with ThreadPoolExecutor(6) as p:
    for s, r in p.map(one, syms): fh[s] = r
json.dump({s: r for s, r in fh.items() if r != 'ERR'}, open('fund_hist.json', 'w'))
fc = chd_fund.load(); out = []
for e in rows:
    r = fh.get(e['sym'])
    if not r or r == 'ERR': continue
    entry = e['t0'] + 4 * H
    f = fc.get(chd_fund.key(e['sym'], e['t0'] + 3 * H)); est = f['fr'] if f and 'miss' not in f else None
    rec = {}
    for k in (6, 12):
        ex_t = entry + k * 4 * H
        rec[k] = sum(x for t, x in r if entry < t <= ex_t)         # short dostaje przy dodatnim, płaci przy ujemnym
    out.append((e, rec, est))
print('z historią funding:', len(out))
for k in (6, 12):
    sel = [e for e, _, _ in out]; s = stats(sel, k, 0.10, -1)
    realized = np.array([rec[k] for _, rec, _ in out]) * 100        # w % ceny (short: + gdy funding dodatni)
    print(f'\nwyjście po {k*4}h: short bez funding: {fmt(s)}; średni realizowany funding {realized.mean():+.2f}% (mediana {np.median(realized):+.2f}%, 10%/90%: {np.quantile(realized,.1):+.2f}/{np.quantile(realized,.9):+.2f})')
    net = np.array([trade(e, k, 0.10, -1) for e, _, _ in out]) - COST + np.array([rec[k] for _, rec, _ in out])
    print(f'   wynik shorta z realizowanym funding: śr {net.mean()*100:+.2f}%  mediana {np.median(net)*100:+.2f}%  wygr {np.mean(net>0)*100:.0f}%  N {len(net)}')
    for oc in (0.15, 0.33):
        idx = [i for i, (e, _, _) in enumerate(out) if e['oi'] >= oc]
        if idx: print(f'   OI ≥ +{oc*100:.0f}%: N {len(idx)} śr z funding {net[idx].mean()*100:+.2f}%  bez funding {np.mean([trade(out[i][0], k, 0.10, -1) - COST for i in idx])*100:+.2f}%')
    # kalibracja: oszacowanie z końca świecy vs realizowany
    ok = [(est * 8 / 8 * (k * 4 / 4) , rec[k]) for e, rec, est in out if est is not None]
