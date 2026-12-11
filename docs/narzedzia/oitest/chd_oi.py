"""Pobieranie OI z CryptoHFTData: z każdego pliku godzinowego zapisujemy tylko pierwszy i ostatni wiersz (bez surowych plików)."""
import urllib.request, urllib.parse, urllib.error, json, time, io, os, sys, datetime as dt
import pyarrow.parquet as pq
import zstandard

CACHE = os.environ.get('OI_CACHE', 'oi_cache.json')
MIN_GAP = 1.1  # s między zapytaniami do API (limit 60/min)

def load():
    return json.load(open(CACHE)) if os.path.exists(CACHE) else {}

def save(c):
    tmp = CACHE + '.tmp'; json.dump(c, open(tmp, 'w')); os.replace(tmp, CACHE)

def key(sym, hour_ms):
    d = dt.datetime.fromtimestamp(hour_ms / 1000, dt.timezone.utc)
    return f"{sym}|{d:%Y-%m-%d}|{d:%H}"

def fetch(sym, hour_ms, dtype='open_interest'):
    d = dt.datetime.fromtimestamp(hour_ms / 1000, dt.timezone.utc)
    f = f"bitget_futures/{d:%Y-%m-%d}/{d:%H}/{sym}_{dtype}.parquet.zst"
    url = 'https://api.cryptohftdata.com/v1/download?' + urllib.parse.urlencode({'file': f})
    for a in range(4):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                data = r.read()
            if data[:4] == b'\x28\xb5\x2f\xfd': data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
            t = pq.read_table(io.BytesIO(data), columns=['timestamp', 'sum_open_interest']).to_pandas()
            if len(t) == 0: return {'miss': 'empty'}
            return {'t0': int(t.timestamp.iloc[0]), 't1': int(t.timestamp.iloc[-1]),
                    'oi0': float(t.sum_open_interest.iloc[0]), 'oi1': float(t.sum_open_interest.iloc[-1]), 'n': len(t)}
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410): 
                body = e.read()[:120].decode('utf8', 'replace')
                if 'no rule allows host' in body: raise RuntimeError('HOST BLOCKED ' + body)
                return {'miss': f'http{e.code}'}
            if e.code == 429: time.sleep(35); continue
            time.sleep(3 * (a + 1))
        except Exception as e:
            time.sleep(3 * (a + 1))
    return {'miss': 'error'}

def run(todo, max_seconds=540):
    """todo: lista (sym, hour_ms). Pobiera brakujące, zapisuje co 25 plików."""
    c = load(); t_start = time.time(); n = 0; last = 0
    for sym, h in todo:
        k = key(sym, h)
        if k in c: continue
        if time.time() - t_start > max_seconds: break
        w = MIN_GAP - (time.time() - last)
        if w > 0: time.sleep(w)
        last = time.time()
        c[k] = fetch(sym, h); n += 1
        if n % 25 == 0: save(c)
    save(c)
    return n, sum(1 for s, h in todo if key(s, h) not in c)
