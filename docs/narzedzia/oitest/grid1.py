import numpy as np, json
from events import build
from chd_oi import load
from common import *
from swingpoi import feats
c = load(); rows = prep_events(build(0.15), c); cb = c4h()
tmid = sorted(e['t0'] for e in rows)[len(rows)//2]
pumps = [e for e in rows if e['dir'] > 0]; dumps = [e for e in rows if e['dir'] < 0]
print('A. PROGI cena × OI: short po pompie (koszt 0,72%). komórka: wszystkie | 1. połowa | 2. połowa (próg podziału', tmid, ')')
for k, stop in ((6, 0.10), (12, 0.10)):
    print(f'\n wyjście {k*4}h, stop 10%')
    print('  cena\\OI   ' + ''.join(f'{"≥+%d%%"%(x*100):>34}' for x in (0.15, 0.25, 0.33, 0.50, 0.75)))
    for pth in (0.15, 0.20, 0.25, 0.30):
        line = f'  ≥{pth*100:.0f}%      '
        for oc in (0.15, 0.25, 0.33, 0.50, 0.75):
            sel = [e for e in pumps if e['ret'] >= pth and e['oi'] >= oc]
            a = stats(sel, k, stop, -1); b = stats([e for e in sel if e['t0'] < tmid], k, stop, -1); d = stats([e for e in sel if e['t0'] >= tmid], k, stop, -1)
            line += f" {a['n'] if a else 0:4d} {a['mean'] if a else 0:+5.2f}({a['t'] if a else 0:+3.1f}) {b['mean'] if b else 0:+5.1f}|{d['mean'] if d else 0:+5.1f} "
        print(line)
print('\nB. KWADRANTY cena×OI (koszt 0,72%), wyjście 24h/48h, stop 10%')
def show(nm, sel, side):
    for k in (6, 12):
        s = stats(sel, k, 0.10, side); a, b = split(sel); sa = stats(a, k, 0.10, side); sb = stats(b, k, 0.10, side)
        print(f'  {nm:42} {k*4:2d}h: {fmt(s)} | 1.poł {fmt(sa)} | 2.poł {fmt(sb)}')
show('pompa, OI spada (≤0%) → SHORT', [e for e in pumps if e['oi'] <= 0], -1)
show('pompa, OI spada (≤0%) → LONG', [e for e in pumps if e['oi'] <= 0], 1)
show('pompa, OI ≥+33% → SHORT', [e for e in pumps if e['oi'] >= .33], -1)
show('pompa, OI ≥+33% → LONG', [e for e in pumps if e['oi'] >= .33], 1)
for x in (0.10, 0.25):
    show(f'zrzut, OI ≥+{x*100:.0f}% → SHORT (kontynuacja)', [e for e in dumps if e['oi'] >= x], -1)
for x in (-0.10, -0.20, -0.30):
    show(f'zrzut, OI ≤{x*100:.0f}% (wypłukanie) → LONG', [e for e in dumps if e['oi'] <= x], 1)
    show(f'zrzut, OI ≤{x*100:.0f}% (wypłukanie) → SHORT', [e for e in dumps if e['oi'] <= x], -1)
print('\nC. SWING + POI (cechy z cen 4H)')
for tol in (0.02, 0.05):
    for e in rows: e['f'] = feats(cb[e['sym']], e, tol=tol)
    print(f'\n tolerancja strefy ±{tol*100:.0f}%')
    P = [e for e in pumps if e['oi'] >= .33]; Dn = [e for e in dumps if e['oi'] <= -.10]
    for nm, grp, side in (('POMPA OI≥+33% → SHORT', P, -1), ('ZRZUT OI≤−10% → LONG', Dn, 1)):
        for lab, f in (('pos=brk (zamknięcie za poziomem swingu)', lambda e: e['f']['pos'] == 'brk'), ('pos=sweep (dotknięcie strefy swingu, bez zamknięcia za nią)', lambda e: e['f']['pos'] == 'sweep'), ('pos=under (nie doszło do swingu)', lambda e: e['f']['pos'] == 'under'),
                       ('POI: ≥1 poziom w strefie', lambda e: e['f']['poi_n'] >= 1), ('POI: ≥2 poziomy (zbieżność)', lambda e: e['f']['poi_n'] >= 2), ('POI: 0 poziomów', lambda e: e['f']['poi_n'] == 0),
                       ('swing w strefie (near sw)', lambda e: e['f']['near']['sw']), ('swing + inny poziom', lambda e: e['f']['near']['sw'] and e['f']['poi_n'] >= 2)):
            sel = [e for e in grp if f(e)]
            for k in (6, 12):
                s = stats(sel, k, 0.10, side); a, b = split(sel)
                print(f'  {nm:24} {lab:56} {k*4:2d}h {fmt(s)} | {fmt(stats(a,k,0.10,side))} | {fmt(stats(b,k,0.10,side))}')
