import numpy as np
from events import build
from chd_oi import load
from common import *
from vpoi import feats_vp
c = load(); rows = prep_events(build(0.15), c)
for e in rows: e['vp'] = feats_vp(e)
ok = [e for e in rows if e['vp'] and e['vp']['vr'] is not None]
print('zdarzeń z profilem', len(ok), 'z', len(rows))
pumps = [e for e in ok if e['dir'] > 0]; dumps = [e for e in ok if e['dir'] < 0]
def show(nm, sel, side, ks=(6, 12)):
    for k in ks:
        s = stats(sel, k, 0.10, side); a, b = split(sel)
        print(f'  {nm:56} {k*4:2d}h {fmt(s)} | {fmt(stats(a,k,0.10,side))} | {fmt(stats(b,k,0.10,side))}')
for oc in (0.33, 0.15):
    P = [e for e in pumps if e['oi'] >= oc]
    print(f'\nPOMPA, OI ≥ +{oc*100:.0f}% → SHORT  (stop 10%, koszt 0,72%)  [wszystkie | 1. poł | 2. poł]')
    show('wszystkie', P, -1)
    for lo, hi in ((0, 2), (2, 5), (5, 10), (10, 1e9)):
        show(f'wolumen świecy / MA20: {lo}–{hi if hi<1e8 else "∞"}×', [e for e in P if lo <= e['vp']['vr'] < hi], -1)
    show('wolumen ≥ 2× MA20', [e for e in P if e['vp']['vr'] >= 2], -1)
    show('wolumen < 2× MA20', [e for e in P if e['vp']['vr'] < 2], -1)
    show('strefa wolumenu (HVN ≥50% POC) przy szczycie świecy', [e for e in P if e['vp']['hvn'] >= .5], -1)
    show('brak strefy wolumenu przy szczycie (HVN <50%)', [e for e in P if e['vp']['hvn'] < .5], -1)
    show('szczyt w ±3% od POC', [e for e in P if e['vp']['poc_dist'] <= .03], -1)
    show('zamknięcie powyżej POC 30 dni', [e for e in P if e['vp']['above_poc']], -1)
    show('zamknięcie poniżej POC 30 dni', [e for e in P if not e['vp']['above_poc']], -1)
    show('HVN + wolumen ≥2× + (swing lub POI)', [e for e in P if e['vp']['hvn'] >= .5 and e['vp']['vr'] >= 2], -1)
print('\nBAZA: wszystkie pompy bez filtra OI, wg wolumenu świecy')
for lo, hi in ((0, 2), (2, 5), (5, 1e9)):
    show(f'wolumen {lo}–{hi if hi<1e8 else "∞"}×', [e for e in pumps if lo <= e['vp']['vr'] < hi], -1, ks=(6,))
print('\nZRZUT, OI ≤ −10% → LONG, wg wolumenu i strefy')
D = [e for e in dumps if e['oi'] <= -.10]
show('wszystkie', D, 1)
show('wolumen ≥ 2×', [e for e in D if e['vp']['vr'] >= 2], 1); show('wolumen ≥ 5×', [e for e in D if e['vp']['vr'] >= 5], 1)
show('HVN przy dołku świecy', [e for e in D if e['vp']['hvn'] >= .5], 1)
print('\nZRZUT, OI ≥ +10% → SHORT wg wolumenu')
D2 = [e for e in dumps if e['oi'] >= .10]
show('wszystkie', D2, -1); show('wolumen ≥ 2×', [e for e in D2 if e['vp']['vr'] >= 2], -1)
