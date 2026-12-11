import time
from oos_events import oos
from events import H
from chd_oi import run, load
p, d, sp, sd = oos()
ev = []
for a, b in zip(sp, sd + [None] * (len(sp) - len(sd))):
    ev.append(a)
    if b: ev.append(b)
todo = []
for e in ev: todo += [(e['sym'], e['t0'] - H), (e['sym'], e['t0'] + 3 * H)]
print('events', len(ev), 'files', len(todo), flush=True)
while True:
    n, left = run(todo, max_seconds=300)
    c = load(); print(time.strftime('%H:%M:%S'), 'seria', n, 'zostało', left, 'w cache', len(c), flush=True)
    if left == 0 or n == 0: break
