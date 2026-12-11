import itertools, datetime as dt, numpy as np
from m15_bt import *
SPLIT = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
cells = []
for stop_mode, buf, tfs, trend in itertools.product(('low', 'zone'), (0.001, 0.005), (('h1',), ('h4',), ('h1', 'h4')), (False, True)):
    row = []
    for tp in (1, 2, 3, 5):
        tr, sk = run(set(tfs), buf, stop_mode, tp, trend)
        a = [x for x in tr if x['t'] < SPLIT]; b = [x for x in tr if x['t'] >= SPLIT]
        s = summ(tr); cells.append((stop_mode, buf, '+'.join(tfs), trend, tp, s, summ(a), summ(b), summ(tr, 0.001)))
        row.append(s)
    print(f"stop {stop_mode:4} bufor {buf*100:.1f}% | TF {'+'.join(tfs).upper():5} | {'z trendem ' if trend else 'bez trendu'} | " + ' | '.join(f"{tp}R: N{s['n']:3d} {s['net']:+.2f}" if s else f"{tp}R: -" for tp, s in zip((1, 2, 3, 5), row)))
ok = [c for c in cells if c[5]]
print('\nkomórek', len(ok), '| dodatnich netto (koszt 0,18%):', sum(c[5]['net'] > 0 for c in ok), '| dodatnich netto przy koszcie 0,10%:', sum(c[8]['net'] > 0 for c in ok), '| z t>=2:', sum(c[5]['t'] >= 2 for c in ok), '| z t<=-2:', sum(c[5]['t'] <= -2 for c in ok))
best = sorted([c for c in ok if c[5]['n'] >= 40], key=lambda c: -c[5]['net'])[:5]
print('5 najlepszych (N>=40):')
for c in best: print(f"  stop {c[0]} buf {c[1]*100:.1f}% TF {c[2]} trend {c[3]} cel {c[4]}R | cała {fmt(c[5])} | I połowa {fmt(c[6])} | II połowa {fmt(c[7])}")
print('średni brutto wszystkich komórek:', round(float(np.mean([c[5]['gross'] for c in ok])), 3), 'R; średni netto:', round(float(np.mean([c[5]['net'] for c in ok])), 3), 'R')
