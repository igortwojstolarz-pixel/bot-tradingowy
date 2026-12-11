"""Test shorta po 24 h na nowych kontraktach BingX (krypto USDT, start od 2025-01-01), świece 1H od startu, funding z API BingX.
Silnik: nlbot.engine (ten sam co w teście na Bitget). Uruchom: python3 bingx_newperp.py > results_bingx_newperp.txt"""
import sys, os, json, time, math, datetime, statistics as st, urllib.request, urllib.parse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nlbot import engine as E
from nlbot.exchanges import get_exchange, RateLimiter
B = 'https://open-api.bingx.com'; HOUR = 3600000; DAY = 86400000
lim = RateLimiter(8)
def get(path, **q):
    for a in range(5):
        lim.wait(); q['timestamp'] = int(time.time() * 1000)
        try:
            j = json.load(urllib.request.urlopen(B + path + '?' + urllib.parse.urlencode(q), timeout=25))
            if j.get('code') == 0: return j.get('data')
        except Exception: pass
        time.sleep(1 + a)
    return None
now = int(time.time() * 1000)
os.makedirs('bingx_probe', exist_ok=True)
if not os.path.exists('bingx_probe/contracts.json'): json.dump(get('/openApi/swap/v2/quote/contracts'), open('bingx_probe/contracts.json', 'w'))
con = [x for x in json.load(open('bingx_probe/contracts.json')) if not x['symbol'].startswith('NC') and x['symbol'].endswith('-USDT') and x.get('launchTime') and x['launchTime'] >= 1735689600000]
con = [x for x in con if x['launchTime'] < now - 26 * HOUR]; con.sort(key=lambda x: x['launchTime'])
bg = get_exchange('bitget'); bperp = {c['base']: c['t_open'] for c in bg.contracts()}; bspot = bg.spot_open_times()
cache = 'bingx_probe/series.json'
data = json.load(open(cache)) if os.path.exists(cache) else {}
for x in con:
    s = x['symbol']; lt = x['launchTime']
    if s in data: continue
    k = get('/openApi/swap/v3/quote/klines', symbol=s, interval='1h', startTime=lt, endTime=lt + 31 * DAY, limit=1440) or []
    f = get('/openApi/swap/v2/quote/fundingRate', symbol=s, startTime=lt, endTime=lt + 32 * DAY, limit=1000) or []
    data[s] = dict(lt=lt, k=sorted([[int(c['time']), float(c['open']), float(c['high']), float(c['low']), float(c['close'])] for c in k]),
                   f=sorted([[int(r['fundingTime']), float(r['fundingRate'])] for r in f]))
json.dump(data, open(cache, 'w'))
def grp(x):
    base = x['asset'] if x.get('asset') else x['symbol'].split('-')[0]; lt = x['launchTime']; old = []
    for src in (bperp.get(base), bspot.get(base)):
        if base in bperp and src is None and src is bperp.get(base): old.append(0)    # kontrakt Bitget bez openTime = stary
        elif src: old.append(src)
    if any(o < lt - DAY for o in old): return 'stare (już na Bitget wcześniej)'
    return 'nowe (brak wcześniejszego wpisu na Bitget)' 
def month(t): return datetime.datetime.fromtimestamp(t / 1000, datetime.timezone.utc).strftime('%Y-%m')
def run(cfg, rows, funding=False):
    out = []
    for x in rows:
        d = data.get(x['symbol']); 
        if not d or len(d['k']) < 30: continue
        te = d['lt'] + int(cfg.entry_offset_h * HOUR); path = [(c[0], c[1], c[2], c[3], c[4]) for c in d['k']]
        i0 = next((i for i, c in enumerate(path) if c[0] >= te), None)
        if i0 is None or i0 >= len(path) - 2: continue
        pos = E.new_position(cfg, x['symbol'], d['lt'], path[i0][0], path[i0][1], 1.0)
        E.advance(cfg, pos, path[i0:])
        if not pos['closed']: E._close(pos, 'czas', pos['last_t'], pos['last_close'], [])
        fund = E.funding_frac(pos, cfg, [tuple(r) for r in d['f']]) if funding else 0.0
        out.append(dict(sym=x['symbol'], g=grp(x), ret=E.result_pct(pos, cfg, fund), fund=cfg.lev * fund * 100, kind=pos['kind'], m=month(d['lt'])))
    return out
def tstat(rs):
    x = [r['ret'] for r in rs]; n = len(x)
    if n < 3: return float('nan')
    m = sum(x) / n; cl = collections.defaultdict(float)
    for r in rs: cl[r['m']] += r['ret'] - m
    se = math.sqrt(sum(v * v for v in cl.values())) / n
    return m / se if se > 0 else float('nan')
def line(name, rs):
    if not rs: print(f'  {name:48s} n=0'); return
    x = [r['ret'] for r in rs]
    print(f"  {name:48s} n={len(rs):3d} średnia {st.mean(x):+6.1f}% (t {tstat(rs):+.1f}) mediana {st.median(x):+6.1f}% zysk>0 {100*sum(1 for v in x if v>0)/len(x):3.0f}% funding śr. {st.mean(r['fund'] for r in rs):+.1f} pp")
print(f'BingX: {len(con)} kontraktów krypto USDT od 2025-01-01 (bez NC*), z danymi {sum(1 for x in con if x["symbol"] in data and len(data[x["symbol"]]["k"])>=30)}; świece 1H, wejście na otwarciu pierwszej świecy 1H po +24 h, 5x, poślizg 0,3%/strona, prowizja 0,05%/strona')
print('UWAGA: lista BingX zawiera tylko aktywne kontrakty (offTime=0 u wszystkich), więc wycofane nie są w próbie\n')
for name, path in (('A: stop 10%, cel 20% ceny', 'bots/bitget_short_a.json'), ('H: stop 10%, trailing 15%', 'bots/bitget_short_trail15.json'), ('J: TP1 50% przy -10%, BE, cel 20%', 'bots/bitget_short_tp1_be.json')):
    cfg = E.load_config(path); cfg.fee = 0.0005
    print(f'== Wariant {name}')
    for fu in (False, True):
        rs = run(cfg, con, fu); print(f"-- {'z funding' if fu else 'bez funding'}")
        line('wszystkie', rs)
        for g in sorted({r['g'] for r in rs}): line(g, [r for r in rs if r['g'] == g])
        if fu or True:
            for per, lo, hi in (('start 2025', '2025-01', '2025-12'), ('start 2026', '2026-01', '2026-12')):
                line(f'{per} (wszystkie)', [r for r in rs if lo <= r['m'] <= hi])
    print()

print('== Wariant A, tylko "nowe": podział na rok i na pół roku, z funding')
cfg = E.load_config('bots/bitget_short_a.json'); cfg.fee = 0.0005
rs = [r for r in run(cfg, con, True) if r['g'].startswith('nowe')]
for per, lo, hi in (('2025 H1', '2025-01', '2025-06'), ('2025 H2', '2025-07', '2025-12'), ('2026 H1', '2026-01', '2026-06'), ('2026 H2', '2026-07', '2026-12')):
    line(per, [r for r in rs if lo <= r['m'] <= hi])
print('rodzaje wyjścia (nowe, A, z funding):', dict(collections.Counter(r['kind'] for r in rs)))
print('kontrakty z ujemnym funding średnio poniżej -1 pp:', sum(1 for r in rs if r['fund'] < -1), 'z', len(rs))
