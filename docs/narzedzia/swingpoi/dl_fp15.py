"""Pobiera godzinowe pliki trades BTC i zapisuje footprint z podziałem na kwadranse: hour -> {q: (bins, bid, ask)}"""
import urllib.request, urllib.parse, urllib.error, io, time, os, json, pickle, datetime as dt
import numpy as np, pyarrow.parquet as pq, zstandard
BIN = 5.0; OUT = '/home/claude/skaner/fp_data/fp15_btc.pkl'
def fetch(hour_ms, sym='BTCUSDT'):
    d = dt.datetime.fromtimestamp(hour_ms / 1000, dt.timezone.utc)
    url = 'https://api.cryptohftdata.com/v1/download?' + urllib.parse.urlencode({'file': f"bitget_futures/{d:%Y-%m-%d}/{d:%H}/{sym}_trades.parquet.zst"})
    for a in range(4):
        try:
            with urllib.request.urlopen(url, timeout=90) as r: data = r.read()
            if data[:4] == b'\x28\xb5\x2f\xfd': data = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
            t = pq.read_table(io.BytesIO(data), columns=['price', 'quantity', 'is_buyer_maker', 'trade_time']).to_pandas()
            if len(t) == 0: return {'miss': 'empty'}
            pb = np.floor(t.price.astype(float).values / BIN).astype(np.int64); q = t.quantity.astype(float).values; bm = t.is_buyer_maker.values.astype(bool)
            qq = np.clip(((t.trade_time.astype(np.int64).values - hour_ms) // 900000), 0, 3).astype(int); res = {}
            for k in range(4):
                m = qq == k
                if not m.any(): res[k] = (np.zeros(0, np.int32), np.zeros(0, np.float32), np.zeros(0, np.float32)); continue
                u, inv = np.unique(pb[m], return_inverse=True)
                res[k] = (u.astype(np.int32), np.bincount(inv, weights=np.where(bm[m], q[m], 0.0), minlength=len(u)).astype(np.float32), np.bincount(inv, weights=np.where(~bm[m], q[m], 0.0), minlength=len(u)).astype(np.float32))
            return res
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410): return {'miss': f'http{e.code}'}
            if e.code == 429: time.sleep(35); continue
            time.sleep(3 * (a + 1))
        except Exception: time.sleep(3 * (a + 1))
    return {'miss': 'error'}
if __name__ == '__main__':
    hours = json.load(open('/home/claude/skaner/footprint/hours3.json'))
    c = pickle.load(open(OUT, 'rb')) if os.path.exists(OUT) else {}; last = 0; n = 0
    for h in hours:
        if h in c: continue
        w = 1.15 - (time.time() - last)
        if w > 0: time.sleep(w)
        last = time.time(); c[h] = fetch(h); n += 1
        if n % 25 == 0: pickle.dump(c, open(OUT + '.tmp', 'wb')); os.replace(OUT + '.tmp', OUT); print(n, len(c), 'z', len(hours), time.strftime('%H:%M:%S'), flush=True)
    pickle.dump(c, open(OUT + '.tmp', 'wb')); os.replace(OUT + '.tmp', OUT); print('KONIEC', len(c), flush=True)
