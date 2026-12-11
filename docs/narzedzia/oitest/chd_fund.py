"""Funding z plików mark_price (ostatni wiersz godziny)."""
import urllib.request, urllib.parse, urllib.error, json, time, io, os, datetime as dt
import pyarrow.parquet as pq, zstandard
CACHE = os.environ.get('FUND_CACHE', 'fund_cache.json'); MIN_GAP = 1.1
def load(): return json.load(open(CACHE)) if os.path.exists(CACHE) else {}
def save(c): json.dump(c, open(CACHE + '.tmp', 'w')); os.replace(CACHE + '.tmp', CACHE)
def key(sym, h):
    d = dt.datetime.fromtimestamp(h / 1000, dt.timezone.utc); return f"{sym}|{d:%Y-%m-%d}|{d:%H}"
def fetch(sym, h):
    d = dt.datetime.fromtimestamp(h / 1000, dt.timezone.utc)
    url = 'https://api.cryptohftdata.com/v1/download?' + urllib.parse.urlencode({'file': f"bitget_futures/{d:%Y-%m-%d}/{d:%H}/{sym}_mark_price.parquet.zst"})
    for a in range(4):
        try:
            with urllib.request.urlopen(url, timeout=90) as r: data = r.read()
            if data[:4] == b'\x28\xb5\x2f\xfd': data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
            t = pq.read_table(io.BytesIO(data), columns=['event_time', 'mark_price', 'funding_rate', 'next_funding_time']).to_pandas()
            if len(t) == 0: return {'miss': 'empty'}
            return {'t1': int(t.event_time.iloc[-1]), 'mark': float(t.mark_price.iloc[-1]), 'fr': float(t.funding_rate.iloc[-1]), 'nft': int(t.next_funding_time.iloc[-1])}
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410): return {'miss': f'http{e.code}'}
            if e.code == 429: time.sleep(35); continue
            time.sleep(3 * (a + 1))
        except Exception: time.sleep(3 * (a + 1))
    return {'miss': 'error'}
def run(todo, max_seconds=300):
    c = load(); t0 = time.time(); n = 0; last = 0
    for s, h in todo:
        k = key(s, h)
        if k in c: continue
        if time.time() - t0 > max_seconds: break
        w = MIN_GAP - (time.time() - last)
        if w > 0: time.sleep(w)
        last = time.time(); c[k] = fetch(s, h); n += 1
        if n % 25 == 0: save(c)
    save(c); return n, sum(1 for s, h in todo if key(s, h) not in c)
