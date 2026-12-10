"""Historia funding z publicznego API Bitget do CSV (t_ms,rate). python3 fetch_funding.py BTCUSDT data/BTCUSDT_funding.csv"""
import sys, json, time, urllib.request, urllib.parse, datetime
sym, out = sys.argv[1:3]
rows = {}
for page in range(1, 400):
    q = urllib.parse.urlencode({'symbol': sym, 'productType': 'usdt-futures', 'pageSize': 100, 'pageNo': page})
    j = None
    for a in range(4):
        try: j = json.load(urllib.request.urlopen('https://api.bitget.com/api/v2/mix/market/history-fund-rate?' + q, timeout=20)); break
        except Exception: time.sleep(1.5 * (a + 1))
    d = (j or {}).get('data') or []
    if not d: break
    for x in d: rows[int(x['fundingTime'])] = float(x['fundingRate'])
    time.sleep(0.08)
ts = sorted(rows)
with open(out, 'w') as f:
    f.write('t,rate\n')
    for t in ts: f.write(f'{t},{rows[t]}\n')
fmt = lambda t: datetime.datetime.fromtimestamp(t / 1000, datetime.timezone.utc).strftime('%Y-%m-%d')
gaps = sorted(set(ts[i] - ts[i-1] for i in range(1, len(ts))))
print(f'{sym}: {len(ts)} wpisów funding, {fmt(ts[0])} .. {fmt(ts[-1])}, odstępy (h): {[g/3600000 for g in gaps][:6]}')
