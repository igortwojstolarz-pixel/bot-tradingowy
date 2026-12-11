import os
"""Świece 4H z wolumenem (do profilu wolumenu) dla symboli, na których były zdarzenia."""
import sys, json, time, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from concurrent.futures import ThreadPoolExecutor
from nlbot.exchanges import get_exchange, RateLimiter
from events import build
from oos_events import oos
ex = get_exchange('bitget'); ex.lim = RateLimiter(10)
syms = {e['sym'] for e in build(0.15)} | {e['sym'] for e in oos()[2] + oos()[3]}
print('symboli', len(syms), flush=True)
t0 = int(time.mktime(time.strptime('2025-11-20', '%Y-%m-%d'))) * 1000; t1 = int(time.time() * 1000); step = 4 * 3600_000
def one(s):
    rows = {}; cur = t0
    try:
        while cur < t1:
            end = min(cur + 200 * step, t1)
            for r in ex._get('/api/v2/mix/market/history-candles', symbol=s, productType='USDT-FUTURES', granularity='4H', startTime=int(cur), endTime=int(end), limit=200):
                rows[int(r[0])] = (int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5]))
            cur = end
        return s, [rows[t] for t in sorted(rows)]
    except Exception as e: return s, 'ERR ' + str(e)[:80]
out = {}; n = 0
with ThreadPoolExecutor(8) as p:
    for s, r in p.map(one, sorted(syms)):
        out[s] = r; n += 1
        if n % 25 == 0: print(n, flush=True)
json.dump(out, open('c4hv.json', 'w')); print('ERR', sum(isinstance(v, str) for v in out.values()), 'saved', len(out), flush=True)
