import sys, json, time, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from concurrent.futures import ThreadPoolExecutor
from nlbot.exchanges import get_exchange, RateLimiter
ex = get_exchange('bitget'); ex.lim = RateLimiter(10)
pairs = json.load(open('pairs.json'))
t0 = int(time.mktime(time.strptime('2024-10-15', '%Y-%m-%d'))) * 1000; t1 = int(time.time() * 1000); H = 3600_000
def one(s):
    rows = {}; cur = t0
    try:
        while cur < t1:
            end = min(cur + 200 * H, t1)
            for r in ex._get('/api/v2/mix/market/history-candles', symbol=s, productType='USDT-FUTURES', granularity='1H', startTime=int(cur), endTime=int(end), limit=200):
                rows[int(r[0])] = (int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5]))
            cur = end
        return s, [rows[t] for t in sorted(rows)]
    except Exception as e: return s, 'ERR ' + str(e)[:80]
out = {}
with ThreadPoolExecutor(8) as p:
    for s, r in p.map(one, pairs):
        out[s] = r; print(s, len(r) if not isinstance(r, str) else r, flush=True)
json.dump(out, open('h1.json', 'w')); print('saved', len(out), flush=True)
