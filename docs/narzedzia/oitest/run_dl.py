import random, sys, time
from events import build, H
from chd_oi import run, load, key
th = float(sys.argv[1]); ev = build(th)
random.Random(1).shuffle(ev)
todo = []
for e in ev:
    todo += [(e['sym'], e['t0'] - H), (e['sym'], e['t0'] + 3 * H)]
print('events', len(ev), 'files', len(todo), flush=True)
while True:
    n, left = run(todo, max_seconds=300)
    c = load(); miss = sum(1 for v in c.values() if 'miss' in v)
    print(time.strftime('%H:%M:%S'), 'pobrano w serii', n, 'zostało', left, 'braków', miss, 'w cache', len(c), flush=True)
    if left == 0 or n == 0: break
