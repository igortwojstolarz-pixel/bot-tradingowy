import os
import sys, numpy as np, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from nlbot.exchanges import get_exchange
from events import build, H
from chd_oi import load as load_oi
import chd_fund
from common import *
ex = get_exchange('bitget'); ivl = {c['symbol']: c['fund_interval_h'] for c in ex.contracts()}
fc = chd_fund.load()
rows = [e for e in prep_events(build(0.15), load_oi()) if e['dir'] > 0 and e['oi'] >= 0.15]
for e in rows:
    f = fc.get(chd_fund.key(e['sym'], e['t0'] + 3 * H))
    e['fr'] = None
    if f and 'miss' not in f and f['t1'] >= e['t0'] + 4 * H - 120_000:
        try: h = float(ivl.get(e['sym']) or 8)
        except Exception: h = 8.0
        e['fr'] = f['fr'] * 8 / h; e['fint'] = h
R = [e for e in rows if e['fr'] is not None]
print('pomp z OI≥+15% i funding:', len(R), 'z', len(rows), '| interwały:', {h: sum(1 for e in R if e['fint'] == h) for h in sorted({e['fint'] for e in R})})
fr = np.array([e['fr'] for e in R]) * 100
print('funding na 8h (%): kwartyle', np.round(np.quantile(fr, [.1, .25, .5, .75, .9]), 4))
def carry(e, k):          # szacunek: funding z końca świecy utrzymuje się przez czas trzymania; short dostaje przy fr>0
    return e['fr'] * (k * 4 / 8)
def row(nm, sel, ks=(6, 12)):
    for k in ks:
        s = stats(sel, k, 0.10, -1)
        if not s: print(f'  {nm:46} {k*4}h za mało'); continue
        cr = np.mean([carry(e, k) for e in sel]) * 100
        a, b = split(sel); sa, sb = stats(a, k, 0.10, -1), stats(b, k, 0.10, -1)
        print(f'  {nm:46} {k*4:2d}h {fmt(s)} | z fundingiem (szac.) {s["mean"] + cr:+5.2f}% | 1.poł {fmt(sa)} | 2.poł {fmt(sb)}')
print('\nPOMPA OI ≥ +15% → SHORT, wg funding (na 8h)')
row('wszystkie', R)
for lo, hi, nm in ((-9, 0, 'funding ≤ 0'), (0, 0.0001, '0 – 0,01%'), (0.0001, 0.0003, '0,01 – 0,03%'), (0.0003, 9, '> 0,03%')):
    row(f'funding {nm}', [e for e in R if lo < e['fr'] <= hi] if lo > -9 else [e for e in R if e['fr'] <= hi])
for oc in (0.33,):
    P = [e for e in R if e['oi'] >= oc]
    print(f'\nPOMPA OI ≥ +{oc*100:.0f}%')
    row('wszystkie', P)
    row('funding > 0,01%', [e for e in P if e['fr'] > 0.0001]); row('funding ≤ 0,01%', [e for e in P if e['fr'] <= 0.0001])
    row('funding ≤ 0', [e for e in P if e['fr'] <= 0])
