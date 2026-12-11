import sys, json, time, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from concurrent.futures import ThreadPoolExecutor
from nlbot.exchanges import get_exchange, RateLimiter
import nlbot.exchanges as X
ex = get_exchange('bitget'); ex.lim = RateLimiter(12)
con = [c for c in ex.contracts() if not c['is_rwa'] and c['active']]
print('contracts', len(con), flush=True)
t0 = int(time.mktime(time.strptime('2025-12-20', '%Y-%m-%d'))) * 1000
t1 = int(time.time() * 1000)
out = json.load(open('c4h.json')) if os.path.exists('c4h.json') else {}
todo = [c for c in con if c['symbol'] not in out or isinstance(out[c['symbol']], str)]
def one(c):
    try: return c['symbol'], ex.candles(c['symbol'], '4H', t0, t1)
    except Exception as e: return c['symbol'], 'ERR ' + str(e)[:100]
done = 0
with ThreadPoolExecutor(16) as p:
    for s, r in p.map(one, todo):
        out[s] = r; done += 1
        if done % 25 == 0: print(done, flush=True); json.dump(out, open('c4h.json', 'w'))
json.dump(out, open('c4h.json', 'w'))
print('ERR', sum(1 for v in out.values() if isinstance(v, str)), 'saved', len(out), flush=True)
