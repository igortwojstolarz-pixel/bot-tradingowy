"""Pobiera historię świec perpów USDT z publicznego API Bitget do CSV (t_ms,o,h,l,c,vol).
Użycie: python3 fetch_bitget.py BTCUSDT 4H 2021-01-01 data/BTCUSDT_4H.csv"""
import sys, json, time, datetime, urllib.request, urllib.parse

sym, gran, since, out = sys.argv[1:5]
t_min = int(datetime.datetime.strptime(since, '%Y-%m-%d').replace(tzinfo=datetime.timezone.utc).timestamp() * 1000)
end = int(time.time() * 1000)
rows = {}
for _ in range(400):
    q = urllib.parse.urlencode({'symbol': sym, 'productType': 'usdt-futures', 'granularity': gran, 'endTime': end, 'limit': 200})
    url = 'https://api.bitget.com/api/v2/mix/market/history-candles?' + q
    for attempt in range(4):
        try:
            j = json.load(urllib.request.urlopen(url, timeout=20)); break
        except Exception as e:
            time.sleep(1.5 * (attempt + 1)); j = None
    if not j or j.get('code') != '00000' or not j['data']:
        print('koniec/błąd:', (j or {}).get('msg')); break
    for x in j['data']:
        rows[int(x[0])] = x
    oldest = min(int(x[0]) for x in j['data'])
    if oldest <= t_min or oldest >= end:
        break
    end = oldest
    time.sleep(0.08)
ts = sorted(t for t in rows if t >= t_min)
with open(out, 'w') as f:
    f.write('t,o,h,l,c,v\n')
    for t in ts:
        x = rows[t]; f.write(','.join([str(t), x[1], x[2], x[3], x[4], x[5]]) + '\n')
d = lambda t: datetime.datetime.fromtimestamp(t / 1000, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M')
print(f'{sym} {gran}: {len(ts)} świec, {d(ts[0])} .. {d(ts[-1])}')
