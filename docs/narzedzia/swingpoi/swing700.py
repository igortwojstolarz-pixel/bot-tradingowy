"""BTC: swing low/high wg zasad ze wskaźnika (RV>=2 vs 20 świec, >=700 BID w dolnej strefie / >=700 ASK w górnej, knot >10% zakresu, inaczej 25% zakresu,
obie strony -> większa absorpcja, remis -> brak, grupowanie 5 świec) i ODBICIA od strefy swingu. Absorpcja z prawdziwych transakcji (BTC), próg 700 BTC dosłownie."""
import sys, numpy as np
import bt, zones, fpzones as fz
from zones import H, arrays, resample, rv, wick_zones
from simk import sim_k, stats, fmt
from bt2 import rows, inwin
THR, GROUP = 700.0, 5
s1 = arrays(rows); s4 = resample(s1, 4); R1, R4 = rv(s1), rv(s4)
def marks(s, rvv, k, thr=THR, group=GROUP):
    ev = []; last = {'G': -99, 'R': -99}; lz = {}; cnt = {'G': 0, 'R': 0}
    for i in range(20, len(s['t'])):
        if not (rvv[i] >= 2): continue
        z = wick_zones(s, i)
        if not z: continue
        low, up, r = z
        a = fz.absorb(s['t'][i], k, *low); b = fz.absorb(s['t'][i], k, *up)
        if a is None or b is None: continue
        bl, au = a[0], b[1]; ql, qu = bl >= thr, au >= thr
        if ql and qu:
            if abs(bl - au) < 1e-9: continue
            side = 'low' if bl > au else 'high'
        elif ql: side = 'low'
        elif qu: side = 'high'
        else: continue
        typ, (zb, zt) = ('G', low) if side == 'low' else ('R', up)
        if i - last[typ] <= group and typ in lz: zb, zt = min(zb, lz[typ][0]), max(zt, lz[typ][1])      # grupowanie: znaczniki w odstępie <=5 świec scalają strefę
        last[typ] = i; lz[typ] = (zb, zt); cnt[typ] += 1
        ev.append((s['t'][i] + k * H, typ, zb, zt, i, True))
    return ev, cnt
def signals(tf):
    e1, c1 = marks(s1, R1, 1); e4, c4 = marks(s4, R4, 4)
    ev = {'h1': e1, 'h4': e4, 'both': e1 + e4}[tf]
    bt.poi_events = lambda s, rvv, rv_min=2.0, confirm=3: []
    bt.fractal_events = lambda s4_, rv4_, w=3: ev
    _, sg = bt.build_signals('BTCUSDT', rows)
    return [g for g in sg if inwin(g['t'])], (c1, c4)
if __name__ == '__main__':
    for tf in ('h1', 'h4', 'both'):
        sg, (c1, c4) = signals(tf)
        print(f"\n=== swing z zasad wskaźnika, próg {THR:.0f} BTC, grupowanie {GROUP} świec, TF {tf.upper()} | znaczniki w całym zbiorze: H1 low {c1['G']} high {c1['R']}, H4 low {c4['G']} high {c4['R']} | sygnałów odbicia w oknie 27.12.2025–11.12.2026: {len(sg)} (long {sum(g['d'] > 0 for g in sg)}, short {sum(g['d'] < 0 for g in sg)})")
        for trend in (False, True):
            fl = [g for g in sg if g['trend'] or not trend]
            print(f"-- {'z trendem EMA50 H4' if trend else 'bez filtra trendu'}")
            for k in (1, 2, 3, 5, 7):
                tr = sim_k(s1, fl, 0.001, 'tp' + str(k), False)
                print(f"   cel {k}R: {fmt(stats(tr))}")
            for nm, d in (('long', 1), ('short', -1)):
                tr = sim_k(s1, [g for g in fl if g['d'] == d], 0.001, 'tp2', False); print(f"   cel 2R, tylko {nm}: {fmt(stats(tr))}")
            tr = sim_k(s1, fl, 0.001, 'tp2', True); print(f"   (kierunek odwrócony, cel 2R: {fmt(stats(tr))})")
