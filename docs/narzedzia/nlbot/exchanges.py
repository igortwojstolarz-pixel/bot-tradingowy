"""Adaptery giełd: tylko publiczne dane rynkowe, bez kluczy i bez podpisów. Wspólny limiter zapytań i cache,
dzięki czemu kilka botów działających jednocześnie nie przeciąża API ani nie pyta dwa razy o to samo."""
import json, time, threading, urllib.request, urllib.parse

MIN = 60000; HOUR = 3600000; DAY = 86400000

class RateLimiter:
    def __init__(self, per_sec=8):
        self.gap = 1.0 / per_sec; self.next = 0.0; self.lock = threading.Lock()
    def wait(self):
        with self.lock:
            now = time.monotonic(); t = max(now, self.next); self.next = t + self.gap
        if t > now: time.sleep(t - now)

class TTLCache:
    def __init__(self): self.d = {}; self.lock = threading.Lock()
    def get(self, key, ttl, fn):
        now = time.time()
        with self.lock:
            hit = self.d.get(key)
            if hit and now - hit[0] < ttl: return hit[1]
        val = fn()
        with self.lock: self.d[key] = (time.time(), val)
        return val

class Exchange:
    """Interfejs. Wszystkie czasy w ms UTC. Świeca = (t, o, h, l, c); t = otwarcie."""
    name = '?'
    def contracts(self): raise NotImplementedError          # [{symbol, base, t_open, is_rwa, active}]
    def spot_open_times(self): raise NotImplementedError    # {base: t_open_ms}
    def candles(self, symbol, gran, t_from, t_to): raise NotImplementedError   # gran: '5m'|'1H'|'4H'|'1D'
    def funding_history(self, symbol, since_ms): raise NotImplementedError     # [(t, rate)]
    def open_interest(self, symbol): raise NotImplementedError                 # float
    @staticmethod
    def gran_ms(gran): return {'5m': 5 * MIN, '1H': HOUR, '4H': 4 * HOUR, '1D': DAY}[gran]

class Bitget(Exchange):
    name = 'bitget'
    BASE = 'https://api.bitget.com'
    def __init__(self, limiter=None, cache=None):
        self.lim = limiter or RateLimiter(); self.cache = cache or TTLCache()
    def _get(self, path, **q):
        url = self.BASE + path + '?' + urllib.parse.urlencode(q); last = None
        for a in range(5):
            self.lim.wait()
            try:
                j = json.load(urllib.request.urlopen(url, timeout=25))
                if j.get('code') == '00000': return j['data']
                last = f"code {j.get('code')} {j.get('msg')}"
            except Exception as e: last = str(e)
            time.sleep(0.8 * (a + 1))
        raise RuntimeError(f'Bitget {path}: {last}')
    def contracts(self):
        def f():
            out = []
            for x in self._get('/api/v2/mix/market/contracts', productType='USDT-FUTURES'):
                out.append(dict(symbol=x['symbol'], base=x['baseCoin'], t_open=int(x['openTime']) if x.get('openTime') else None,
                                is_rwa=(x.get('isRwa') == 'YES'), active=(x.get('symbolStatus') == 'normal'),
                                fund_interval_h=x.get('fundInterval')))
            return out
        return self.cache.get(('contracts',), 300, f)
    def spot_open_times(self):
        def f():
            return {x['baseCoin']: int(x['openTime']) for x in self._get('/api/v2/spot/public/symbols')
                    if x.get('quoteCoin') == 'USDT' and x.get('openTime')}
        return self.cache.get(('spot',), 3600, f)
    def candles(self, symbol, gran, t_from, t_to):
        step = self.gran_ms(gran)
        def f():
            rows = {}; cur = t_from
            while cur < t_to:
                end = min(cur + 200 * step, t_to)
                for r in self._get('/api/v2/mix/market/history-candles', symbol=symbol, productType='USDT-FUTURES',
                                   granularity=gran, startTime=int(cur), endTime=int(end), limit=200):
                    rows[int(r[0])] = (int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]))
                cur = end
            return [rows[t] for t in sorted(rows) if t_from <= t < t_to]
        return self.cache.get(('c', symbol, gran, int(t_from), int(t_to)), 45, f)
    def funding_history(self, symbol, since_ms):
        def f():
            rows = {}
            for page in range(1, 30):
                d = self._get('/api/v2/mix/market/history-fund-rate', symbol=symbol, productType='USDT-FUTURES', pageSize=100, pageNo=page)
                if not d: break
                for x in d: rows[int(x['fundingTime'])] = float(x['fundingRate'])
                if min(rows) <= since_ms: break
            return sorted((t, r) for t, r in rows.items() if t > since_ms)
        return self.cache.get(('f', symbol, int(since_ms)), 120, f)
    def open_interest(self, symbol):
        def f():
            d = self._get('/api/v2/mix/market/open-interest', symbol=symbol, productType='USDT-FUTURES')
            return float(d['openInterestList'][0]['size'])
        return self.cache.get(('oi', symbol), 30, f)

class BingX(Exchange):
    """SZKIELET: adapter jeszcze niezaimplementowany, ale API sprawdzone (11.12.2026, host open-api.bingx.com, dane publiczne
    bez klucza, wymagany parametr timestamp). Zweryfikowane fakty:
      lista kontraktów   GET /openApi/swap/v2/quote/contracts  -> pole launchTime (data startu, ms), status (1 = aktywny, 25 = NC*),
                         symbol BTC-USDT; prefiks NC* (NCSK akcje, NCFX waluty, NCCO surowce) to tradfi, nie krypto; brak kontraktów wycofanych (offTime=0 u wszystkich)
      świece             GET /openApi/swap/v3/quote/klines (symbol, interval, startTime, endTime, limit do 1440), zwraca listę słowników
                         {open, high, low, close, volume, time}; 1h od startu kontraktu działa wstecz do stycznia 2025 (BTC: 700 dni),
                         15m tylko ok. 90-120 dni, 5m tylko ok. 30-60 dni
      funding            GET /openApi/swap/v2/quote/fundingRate (symbol, startTime, endTime, limit do 1000) -> fundingRate, fundingTime
      open interest      GET /openApi/swap/v2/quote/openInterest (symbol) -> tylko bieżący
    Do zrobienia: klasa z tymi metodami, mapowanie symbolu BASE-USDT <-> BASEUSDT, ścieżka ceny tylko z 1H."""
    name = 'bingx'
    def __init__(self, limiter=None, cache=None): self.lim = limiter or RateLimiter(); self.cache = cache or TTLCache()
    def _nope(self): raise NotImplementedError('Adapter BingX nie jest zaimplementowany (brak dostępu do hosta, nietestowany).')
    def contracts(self): self._nope()
    def spot_open_times(self): self._nope()
    def candles(self, symbol, gran, t_from, t_to): self._nope()
    def funding_history(self, symbol, since_ms): self._nope()
    def open_interest(self, symbol): self._nope()

REGISTRY = {'bitget': Bitget, 'bingx': BingX}
_shared = {}
_shared_lock = threading.Lock()
def get_exchange(name):
    """Jedna instancja (z jednym limiterem i cache) na giełdę, wspólna dla wszystkich botów w procesie."""
    with _shared_lock:
        if name not in _shared: _shared[name] = REGISTRY[name](RateLimiter(8), TTLCache())
        return _shared[name]
