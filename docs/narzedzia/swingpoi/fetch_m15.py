import sys, json, time, os, calendar
sys.path.insert(0, '/home/claude/bot-tradingowy/docs/narzedzia')
from nlbot.exchanges import get_exchange, RateLimiter
ex = get_exchange('bitget'); ex.lim = RateLimiter(8)
t0 = calendar.timegm(time.strptime('2025-12-20', '%Y-%m-%d')) * 1000; t1 = int(time.time() * 1000); M = 15 * 60_000
rows = {}; cur = t0
while cur < t1:
    end = min(cur + 200 * M, t1)
    for r in ex._get('/api/v2/mix/market/history-candles', symbol='BTCUSDT', productType='USDT-FUTURES', granularity='15m', startTime=int(cur), endTime=int(end), limit=200):
        rows[int(r[0])] = (int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5]))
    cur = end
out = [rows[t] for t in sorted(rows)]
json.dump(out, open('m15.json', 'w')); print(len(out), time.strftime('%Y-%m-%d %H:%M', time.gmtime(out[0][0] / 1000)), '->', time.strftime('%Y-%m-%d %H:%M', time.gmtime(out[-1][0] / 1000)))
import numpy as np
t = np.array([r[0] for r in out]); d = np.diff(t); print('luki (>15 min):', int((d > M).sum()), 'największa', int(d.max() / M) if len(d) else 0, 'świec')
