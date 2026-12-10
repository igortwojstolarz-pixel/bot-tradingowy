"""Szuka na Bitget par SPOT USDT, których już nie ma na liście symboli, ale API nadal oddaje historię świec (wycofane).
Zapisuje te z pierwszą świecą od 2021-01-01 do data/dead/SYMBOL.csv (dzienne, ok. 1000 dni od startu). Czyta /tmp/cand.json."""
import json, time, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor
DAY = 86400000; T21 = 1609459200000; now = int(time.time() * 1000)
cand = json.load(open('/tmp/cand.json'))
def get(u):
    for a in range(3):
        try: return json.load(urllib.request.urlopen(u, timeout=25))
        except urllib.error.HTTPError as e:
            if e.code == 400: return {'code': '400'}
            time.sleep(0.6 * (a + 1))
        except Exception: time.sleep(0.6 * (a + 1))
    return None
def candles(sym, end):
    j = get('https://api.bitget.com/api/v2/spot/market/history-candles?' + urllib.parse.urlencode({'symbol': sym, 'granularity': '1day', 'endTime': end, 'limit': 200}))
    return j['data'] if j and j.get('code') == '00000' and j.get('data') else []
def one(sym):
    if not candles(sym, now): return sym, 'brak'
    pre = candles(sym, T21)                                  # coś przed 2021 -> stara moneta
    if pre: return sym, 'stara'
    rows = {}; first = None; k = 0
    while True:
        k += 1; end = T21 + k * 200 * DAY
        if end > now + 200 * DAY: break
        rs = candles(sym, end)
        for r in rs: rows[int(r[0])] = r
        if rows and first is None: first = min(rows)
        if first is not None and end >= first + 1000 * DAY: break
        time.sleep(0.04)
    if not rows: return sym, 'pusta'
    ts = sorted(rows)
    with open(f'data/dead/{sym}.csv', 'w') as f:
        f.write('t,o,h,l,c,v,q\n')
        for t in ts: r = rows[t]; f.write(','.join([str(t), r[1], r[2], r[3], r[4], r[5], r[6]]) + '\n')
    return sym, 'ok'
with ThreadPoolExecutor(6) as ex: res = list(ex.map(one, cand))
import collections; print(collections.Counter(s for _, s in res))
json.dump([s for s, st in res if st == 'ok'], open('data/dead/_lista.json', 'w'))
