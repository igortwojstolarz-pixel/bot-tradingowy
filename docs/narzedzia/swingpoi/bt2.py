import json, sys, datetime as dt, numpy as np
import bt, zones, fpzones as fz
from simk import sim_k, stats, fmt
rows = json.load(open('h1.json'))['BTCUSDT']
def ms(y, m, d): return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)
WIN = [(ms(2025, 12, 27), ms(2026, 12, 12))]   # lato 2025: w plikach trades brakuje ok. połowy transakcji -> pominięte
def inwin(t): return any(a <= t < b for a, b in WIN)
_poi0, _fr0 = zones.poi_events, zones.fractal_events
def signals(thr=None, mode='share'):
    """thr None = stary zastępnik (świece), inaczej prawdziwa absorpcja"""
    if thr is None: bt.poi_events, bt.fractal_events = _poi0, _fr0
    else:
        bt.poi_events = lambda s, rvv, rv_min=2.0, confirm=3: fz.poi_events_real(s, rvv, int((s['t'][1] - s['t'][0]) // zones.H), thr, mode)
        bt.fractal_events = lambda s4, rv4, w=3: fz.swing_events_real(s4, rv4, thr, mode)
    s1, sg = bt.build_signals('BTCUSDT', rows)
    return s1, [g for g in sg if inwin(g['t'])]
SETS = {'dowolna strefa': lambda g: True, 'swing': lambda g: g['sw'], 'POI': lambda g: g['poi'], 'swing ∩ POI': lambda g: g['sw'] and g['poi'], 'POI ×2+': lambda g: g['poin'] >= 2}
def evaluate(s1, sg, ks=(1, 2, 3, 5, 7), trend=False, mirror=False, buf=0.001):
    out = {}
    for nm, f in SETS.items():
        fl = [g for g in sg if f(g) and (g['trend'] or not trend)]
        out[nm] = [stats(sim_k(s1, fl, buf, 'tp' + str(k), mirror)) for k in ks]
    return out
if __name__ == '__main__':
    mode, thrs = sys.argv[1], [None if x == 'None' else float(x) for x in sys.argv[2:]]
    for thr in thrs:
        s1, sg = signals(thr, mode)
        print(f"\n=== próg {thr} ({mode}) | sygnałów w oknach: {len(sg)} | z tego z rzeczywistej absorpcji: swing {sum(g['sw'] for g in sg)}, POI {sum(g['poi'] for g in sg)}, oba {sum(g['sw'] and g['poi'] for g in sg)}")
        for trend in (False, True):
            for mirror in (False, True):
                ev = evaluate(s1, sg, trend=trend, mirror=mirror)
                print(f"-- {'z trendem EMA50 H4' if trend else 'bez filtra trendu'}, {'kierunek odwrócony' if mirror else 'normalnie'}; cele 2R | 3R | 7R")
                for nm, r in ev.items(): print(f"  {nm:15}", ' | '.join(fmt(r[q]) if r[q] else '  -  ' for q in (1, 2, 4)))
