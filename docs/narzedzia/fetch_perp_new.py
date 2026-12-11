"""Pobiera świece 5m (pierwsze 8 dni) i 1H (pierwsze 45 dni) od otwarcia kontraktu perpetual USDT na Bitget
dla kontraktów krypto (bez RWA/akcji) z polem openTime (czyli otwartych od 2023). Czyta /tmp/perp_contracts.json."""
import json, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
MIN = 60000; now = int(time.time() * 1000)
c = [x for x in json.load(open('/tmp/perp_contracts.json')) if x['isRwa'] == 'NO' and x.get('openTime')]
def get(u):
    for a in range(5):
        try: return json.load(urllib.request.urlopen(u, timeout=25))
        except Exception: time.sleep(0.7 * (a + 1))
    return None
def pull(sym, gran, step_ms, t_from, t_to):
    rows = {}; cur = t_from
    while cur < t_to and cur < now:
        end = min(cur + 200 * step_ms, t_to)
        j = get('https://api.bitget.com/api/v2/mix/market/history-candles?' + urllib.parse.urlencode(
            {'symbol': sym, 'productType': 'USDT-FUTURES', 'granularity': gran, 'startTime': cur, 'endTime': end, 'limit': 200}))
        if j and j.get('code') == '00000':
            for r in j['data']: rows[int(r[0])] = r
        cur = end; time.sleep(0.03)
    return rows
def save(path, rows):
    with open(path, 'w') as f:
        f.write('t,o,h,l,c,v,q\n')
        for t in sorted(rows): r = rows[t]; f.write(','.join([str(t), r[1], r[2], r[3], r[4], r[5], r[6]]) + '\n')
def one(x):
    s = x['symbol']; t0 = int(x['openTime']) - 60 * MIN
    a = pull(s, '5m', 5 * MIN, t0, t0 + 8 * 1440 * MIN + 60 * MIN)
    b = pull(s, '1H', 60 * MIN, t0, t0 + 46 * 1440 * MIN)
    save(f'data/perpnew/{s}_5m.csv', a); save(f'data/perpnew/{s}_1h.csv', b)
    return s, len(a), len(b)
with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(one, c))
print(len(res), 'kontraktów;', sum(1 for _, a, b in res if a == 0), 'bez świec 5m')
