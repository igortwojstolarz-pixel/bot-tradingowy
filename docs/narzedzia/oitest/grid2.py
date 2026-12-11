"""Kontrola na niezależnej próbie: zdarzenia 10–15% w 4H (losowa próbka), te same reguły co dla ≥15%."""
import numpy as np, json
from events import build
from oos_events import oos
from chd_oi import load
from common import *
from swingpoi import feats
from vpoi import feats_vp
c = load()
_, _, sp, sd = oos()
R = prep_events(sp + sd, c); cb = c4h()
for e in R:
    e['f'] = feats(cb[e['sym']], e, tol=0.02); e['vp'] = feats_vp(e)
P = [e for e in R if e['dir'] > 0]; Dn = [e for e in R if e['dir'] < 0]
print(f'OOS (ruch 10–15% w 4H): pompy {len(P)}, zrzuty {len(Dn)} z kompletem OI; OI mediana pomp {np.median([e["oi"] for e in P])*100:+.1f}%')
def row(nm, sel, side, ks=(6, 12)):
    for k in ks:
        s = stats(sel, k, 0.10, side); a, b = split(sel)
        print(f'  {nm:50} {k*4:2d}h {fmt(s)} | {fmt(stats(a,k,0.10,side))} | {fmt(stats(b,k,0.10,side))}')
print('\nPOMPA → SHORT, wg progu OI [wszystkie | 1. poł | 2. poł]')
row('wszystkie pompy (baza)', P, -1)
for oc in (0.15, 0.25, 0.33, 0.50): row(f'OI ≥ +{oc*100:.0f}%', [e for e in P if e['oi'] >= oc], -1)
row('OI ≤ 0 → SHORT', [e for e in P if e['oi'] <= 0], -1)
row('OI ≤ 0 → LONG', [e for e in P if e['oi'] <= 0], 1)
row('OI ≥ +33% → LONG', [e for e in P if e['oi'] >= .33], 1)
print('\nPOMPA OI ≥ +25% → SHORT: swing / POI / wolumen')
Q = [e for e in P if e['oi'] >= .25]
for lab, f in (('pos=brk', lambda e: e['f']['pos'] == 'brk'), ('pos=sweep', lambda e: e['f']['pos'] == 'sweep'), ('pos=under', lambda e: e['f']['pos'] == 'under'),
               ('POI ≥1 poziom (±2%)', lambda e: e['f']['poi_n'] >= 1), ('POI ≥2 poziomy', lambda e: e['f']['poi_n'] >= 2),
               ('HVN przy szczycie (≥50% POC)', lambda e: e['vp'] and e['vp']['hvn'] >= .5), ('brak HVN (<50%)', lambda e: e['vp'] and e['vp']['hvn'] < .5),
               ('zamknięcie poniżej POC30', lambda e: e['vp'] and not e['vp']['above_poc'])):
    row(lab, [e for e in Q if f(e)], -1)
print('\nZRZUT')
row('OI ≥ +10% → SHORT', [e for e in Dn if e['oi'] >= .10], -1)
row('OI ≤ −10% → LONG', [e for e in Dn if e['oi'] <= -.10], 1)
row('OI ≤ −20% → LONG', [e for e in Dn if e['oi'] <= -.20], 1)
