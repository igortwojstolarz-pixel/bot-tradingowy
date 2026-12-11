import itertools, datetime as dt, numpy as np
from m15_bt import *
SPLIT = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
print('=== wariant główny (stop za dołkiem od dotknięcia + 0,1%, strefy H1+H4, zgodnie z trendem H4), cele min. 4R; room = pomiń, gdy przeciwna strefa leży w zasięgu celu')
for room in (0, 1):
    for tp in (4, 5, 6, 7):
        tr, sk = run({'h1', 'h4'}, 0.001, 'low', tp, True, room=(tp if room else 0))
        a = [x for x in tr if x['t'] < SPLIT]; b = [x for x in tr if x['t'] >= SPLIT]
        print(f"{'z filtrem miejsca' if room else 'bez filtra miejsca'} cel {tp}R: cała {fmt(summ(tr))} | I {fmt(summ(a))} | II {fmt(summ(b))} | koszt 0,10%: {summ(tr, 0.001)['net'] if summ(tr, 0.001) else float('nan'):+.2f}R")
print('\n=== mała siatka cel 4R / 6R / 7R: stop (2) x bufor (2) x strefy (3) x trend (2)')
cells = []
for tp in (4, 6, 7):
    for stop_mode, buf, tfs, trend in itertools.product(('low', 'zone'), (0.001, 0.005), (('h1',), ('h4',), ('h1', 'h4')), (False, True)):
        tr, sk = run(set(tfs), buf, stop_mode, tp, trend); s = summ(tr)
        a = summ([x for x in tr if x['t'] < SPLIT]); b = summ([x for x in tr if x['t'] >= SPLIT])
        cells.append((tp, stop_mode, buf, '+'.join(tfs), trend, s, a, b))
ok = [c for c in cells if c[5]]
print('komórek', len(ok), '| dodatnich netto', sum(c[5]['net'] > 0 for c in ok), '| dodatnich w OBU połowach', sum(1 for c in ok if c[6] and c[7] and c[6]['net'] > 0 and c[7]['net'] > 0), '| bez trendu dodatnich', sum(1 for c in ok if not c[4] and c[5]['net'] > 0), '| t>=2:', sum(c[5]['t'] >= 2 for c in ok), '| t<=-2:', sum(c[5]['t'] <= -2 for c in ok))
for c in sorted([c for c in ok if c[5]['n'] >= 40 and c[6] and c[7] and c[6]['net'] > 0 and c[7]['net'] > 0], key=lambda c: -c[5]['net'])[:6]:
    print(f"  cel {c[0]}R stop {c[1]} buf {c[2]*100:.1f}% TF {c[3]} trend {c[4]} | cała {fmt(c[5])} | I {c[6]['net']:+.2f} (N{c[6]['n']}) | II {c[7]['net']:+.2f} (N{c[7]['n']})")
