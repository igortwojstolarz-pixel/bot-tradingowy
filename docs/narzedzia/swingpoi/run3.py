import pickle, numpy as np, random
from run2 import SETS, run, split, stats, fmt, S, SIG, Y25, Y26
from bt import simulate
random.seed(5)
print('\n== DIAGNOSTYKA (bufor 0,1%, TP 2R, każdy retest, bez filtra trendu i z filtrem EMA50 H4): netto, brutto (bez kosztów), lustro (odwrócony kierunek, te same dystanse), placebo (losowy kierunek)')
def g(tr): return np.mean([x['gross'] for x in tr]) if tr else float('nan')
for nm in ('dowolna strefa (baza)', 'SW (swing H4)', 'POI (strefa jak we wskaźniku)', 'SW ∩ POI (nakładają się)', 'SW + RV≥2 (swing wolumenowy)'):
    f = SETS[nm]
    for trend in (False, True):
        tr = run(f, trend, 0.001, 'tp2', False); mir = run(f, trend, 0.001, 'tp2', False, mirror=True)
        # placebo: losowy kierunek na tych samych sygnałach
        pl = []
        for sym, sg in SIG.items():
            fl = [dict(x, d=random.choice((1, -1)), ) for x in sg if x['t'] >= Y25 and f(x) and (x['trend'] or not trend)]
            # dystans stopu liczony od oryginalnego kierunku -> przy zmianie kierunku bufor liczony po stronie strefy; przybliżenie: stosujemy lustro dla połowy
            tr_s = simulate(S[sym], [x for x in sg if x['t'] >= Y25 and f(x) and (x['trend'] or not trend)], 0.001, 'tp2', mirror=False)
            pl += [dict(t, R=t['R'] if random.random() < .5 else None) for t in tr_s]
        s, m = stats(tr), stats(mir)
        print(f"{nm:30} trend={'z' if trend else 'bez'}  netto {fmt(s)} brutto {g(tr):+.3f}R | lustro netto {fmt(m)} brutto {g(mir):+.3f}R | śr. ryzyko {np.mean([x['risk'] for x in tr])*100:.2f}% ceny, śr. trzymanie {np.mean([x['hold'] for x in tr]):.0f} h")
print('\n== BTC osobno (bufor 0,1%, TP 2R, każdy retest)')
for nm in ('dowolna strefa (baza)', 'SW (swing H4)', 'POI (strefa jak we wskaźniku)', 'SW ∩ POI (nakładają się)'):
    for trend in (False, True):
        tr = run(SETS[nm], trend, 0.001, 'tp2', False, syms={'BTCUSDT'}); a, b = split(tr)
        print(f"{nm:30} trend={'z' if trend else 'bez'}  cała {fmt(stats(tr))} | 2025 {fmt(stats(a))} | 2026 {fmt(stats(b))}")
print('\n== po parach: SW ∩ POI, trend z EMA50 H4, bufor 0,5%, TP 3R')
rows = []
for sym in SIG:
    tr = run(SETS['SW ∩ POI (nakładają się)'], True, 0.005, 'tp3', False, syms={sym}); s = stats(tr)
    rows.append((sym, s))
for sym, s in rows: print(f'  {sym:10} {fmt(s)}')
