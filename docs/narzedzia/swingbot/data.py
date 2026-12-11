"""Dane dla swingbota (tylko publiczne API Bitget, bez kluczy): świece z wolumenem, transakcje (agresor kupujący/sprzedający) i absorpcja w strefie."""
import time, math
from concurrent.futures import ThreadPoolExecutor
SYM = 'BTCUSDT'; PT = 'USDT-FUTURES'; MIN = 60000; HOUR = 3600000; BIN = 5.0
STEP = {'1m': MIN, '15m': 15 * MIN, '1H': HOUR, '4H': 4 * HOUR}

class Feed:
    def __init__(self, ex): self.ex = ex
    def candles(self, gran, t_from, t_to):
        """Zamknięte świece (t, o, h, l, c, v_BTC) z [t_from, t_to); ostatnia niepełna świeca jest pomijana."""
        step = STEP[gran]; rows = {}; cur = int(t_from)
        while cur < t_to:
            end = min(cur + 200 * step, t_to)
            for r in self.ex._get('/api/v2/mix/market/history-candles', symbol=SYM, productType=PT, granularity=gran, startTime=int(cur), endTime=int(end), limit=200):
                rows[int(r[0])] = (int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5]))
            cur = end
        return [rows[t] for t in sorted(rows) if t_from <= t and t + step <= t_to]
    def trades(self, t0, t1, sub=5 * MIN, workers=6):
        """Wszystkie transakcje z [t0, t1): lista (ts, cena, ilość, strona agresora 'buy'/'sell'). Okna po 5 min pobierane równolegle, stronicowanie po tradeId."""
        wins = [(s, min(s + sub, t1)) for s in range(int(t0), int(t1), sub)]
        def one(w):
            s, e = w; out = {}; cursor = None
            while True:
                q = dict(symbol=SYM, productType=PT, limit=100, startTime=s, endTime=e - 1)
                if cursor: q['idLessThan'] = cursor
                d = self.ex._get('/api/v2/mix/market/fills-history', **q)
                if not d: break
                for x in d:
                    ts = int(x['ts'])
                    if s <= ts < e: out[x['tradeId']] = (ts, float(x['price']), float(x['size']), x['side'].lower())
                if len(d) < 100: break
                cursor = d[-1]['tradeId']
            return list(out.values())
        with ThreadPoolExecutor(workers) as p: parts = list(p.map(one, wins))
        return [t for part in parts for t in part]
    @staticmethod
    def zone_absorption(trs, low, up):
        """(bid w strefie dolnej, ask w strefie górnej): bid = sprzedaż agresora, ask = kupno agresora; przedziały cenowe po 5 USD (środek przedziału w strefie), jak w testach."""
        bl = au = 0.0
        for ts, px, q, side in trs:
            c = math.floor(px / BIN) * BIN + BIN / 2
            if side == 'sell' and low[0] <= c <= low[1]: bl += q
            elif side == 'buy' and up[0] <= c <= up[1]: au += q
        return bl, au
    def absorption(self, t0, k_hours, low, up):
        """(bid w strefie dolnej, ask w strefie górnej, wolumen łączny) z transakcji API giełdy; None, gdy brak transakcji w oknie"""
        trs = self.trades(t0, t0 + k_hours * HOUR)
        if not trs: return None
        bl, au = self.zone_absorption(trs, low, up)
        return bl, au, sum(q for _, _, q, _ in trs)
    def funding_rate(self):
        d = self.ex._get('/api/v2/mix/market/current-fund-rate', symbol=SYM, productType=PT)
        return float(d[0]['fundingRate']) if d else None
    def open_interest(self):
        d = self.ex._get('/api/v2/mix/market/open-interest', symbol=SYM, productType=PT)
        return float(d['openInterestList'][0]['size'])

    # ---- cena bieżącej (niezamkniętej) świecy
    def forming_open(self, gran, now):
        step = STEP[gran]; t0 = int(now) // step * step
        try:
            for r in self.ex._get('/api/v2/mix/market/history-candles', symbol=SYM, productType=PT, granularity=gran, startTime=t0, endTime=t0 + step, limit=5):
                if int(r[0]) == t0: return float(r[1])
        except Exception: pass
        d = self.ex._get('/api/v2/mix/market/ticker', symbol=SYM, productType=PT)
        return float(d[0]['lastPr'])

class HftFiles:
    """Opcjonalne źródło historii (pliki godzinowe CryptoHFTData; wymaga pyarrow i zstandard). Służy do szybkiego zapełnienia pamięci absorpcji przy pierwszym uruchomieniu
    (1 plik na godzinę, limit 60 zapytań na minutę), zamiast ok. 70 s na godzinę z API giełdy. Dane z plików i z API Bitget zgadzają się co do promila (sprawdzone na jednej godzinie)."""
    def __init__(self):
        import io, urllib.request, urllib.parse, urllib.error, numpy, pyarrow.parquet, zstandard
        self.m = dict(io=io, ur=urllib.request, up=urllib.parse, ue=urllib.error, np=numpy, pq=pyarrow.parquet, zs=zstandard); self.last = 0.0
    def hour(self, h_ms):
        """{bins, bid, ask} dla godziny (przedziały po 5 USD) albo None, gdy pliku nie ma"""
        import datetime as dt
        m = self.m; np = m['np']; d = dt.datetime.fromtimestamp(h_ms / 1000, dt.timezone.utc)
        url = 'https://api.cryptohftdata.com/v1/download?' + m['up'].urlencode({'file': f"bitget_futures/{d:%Y-%m-%d}/{d:%H}/{SYM}_trades.parquet.zst"})
        for a in range(4):
            w = 1.15 - (time.time() - self.last)
            if w > 0: time.sleep(w)
            self.last = time.time()
            try:
                with m['ur'].urlopen(url, timeout=90) as r: data = r.read()
                if data[:4] == b'\x28\xb5\x2f\xfd': data = m['zs'].ZstdDecompressor().stream_reader(m['io'].BytesIO(data)).read()
                t = m['pq'].read_table(m['io'].BytesIO(data), columns=['price', 'quantity', 'is_buyer_maker']).to_pandas()
                if len(t) == 0: return None
                pb = np.floor(t.price.astype(float).values / BIN).astype(np.int64); q = t.quantity.astype(float).values; bm = t.is_buyer_maker.values.astype(bool)
                u, inv = np.unique(pb, return_inverse=True)
                return dict(bins=u, bid=np.bincount(inv, weights=np.where(bm, q, 0.0), minlength=len(u)), ask=np.bincount(inv, weights=np.where(~bm, q, 0.0), minlength=len(u)))
            except m['ue'].HTTPError as e:
                if e.code in (404, 403, 410): return None
                if e.code == 429: time.sleep(35); continue
                time.sleep(3 * (a + 1))
            except Exception: time.sleep(3 * (a + 1))
        return None
    def absorption(self, t0, k_hours, low, up):
        """(bid w strefie dolnej, ask w strefie górnej, wolumen łączny) albo None przy brakującej godzinie"""
        np = self.m['np']; bl = au = tot = 0.0
        for j in range(k_hours):
            f = self.hour(int(t0) + j * HOUR)
            if f is None: return None
            c = f['bins'] * BIN + BIN / 2
            bl += float(f['bid'][(c >= low[0]) & (c <= low[1])].sum()); au += float(f['ask'][(c >= up[0]) & (c <= up[1])].sum()); tot += float(f['bid'].sum() + f['ask'].sum())
        return bl, au, tot
