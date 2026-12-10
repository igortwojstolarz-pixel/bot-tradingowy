"""Pobiera dzienne świece SPOT (Bitget) dla nowych listingów krypto: od dnia startu do ok. 800 dni po starcie.
Użycie: python3 fetch_new.py   (czyta /tmp/spot_usdt.json, zapisuje data/new/SYMBOL.csv i data/new/_lista.csv)"""
import json, time, urllib.request, urllib.parse, datetime, os, sys
from concurrent.futures import ThreadPoolExecutor
DAY = 86400000
sy = json.load(open('/tmp/spot_usdt.json'))
sel = [x for x in sy if x['areaSymbol'] == 'no' and int(x['openTime']) >= 1609459200000]  # od 2021-01-01
now = int(time.time() * 1000)

def get(url):
    for a in range(5):
        try:
            return json.load(urllib.request.urlopen(url, timeout=25))
        except Exception as e:
            time.sleep(0.8 * (a + 1))
    return None

def one(x):
    sym = x['symbol']; t0 = int(x['openTime']); rows = {}
    for k in range(1, 6):
        end = t0 + k * 200 * DAY
        q = urllib.parse.urlencode({'symbol': sym, 'granularity': '1day', 'endTime': end, 'limit': 200})
        j = get('https://api.bitget.com/api/v2/spot/market/history-candles?' + q)
        if j and j.get('code') == '00000':
            for r in j['data']:
                rows[int(r[0])] = r
        if end > now: break
        time.sleep(0.05)
    ts = sorted(t for t in rows if t >= t0 - 2 * DAY)
    with open(f'data/new/{sym}.csv', 'w') as f:
        f.write('t,o,h,l,c,v,q\n')
        for t in ts:
            r = rows[t]; f.write(','.join([str(t), r[1], r[2], r[3], r[4], r[5], r[6]]) + '\n')
    return sym, len(ts)

with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(one, sel))
with open('data/new/_lista.csv', 'w') as f:
    f.write('symbol,base,openTime,status\n')
    for x in sel: f.write(f"{x['symbol']},{x['baseCoin']},{x['openTime']},{x['status']}\n")
print(len(sel), 'symboli;', sum(1 for _, n in res if n == 0), 'bez świec;', sum(n for _, n in res), 'świec razem')
