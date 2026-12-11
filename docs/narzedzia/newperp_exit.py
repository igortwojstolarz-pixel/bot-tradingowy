"""Warianty wyjścia dla shorta po 24 h na nowych kontraktach perp Bitget (rozszerzenie newperp.py): TP1, trailing, stop na wejście; ile monet osiąga dany spadek; konto 200 USD; tempo listingów i funding. Uruchom: python3 -I newperp_exit.py > results_newperp_exit.txt
Ścieżka ceny: świece 5m w pierwszym tygodniu, potem 1H. Wejście = otwarcie pierwszej świecy po upływie offsetu od startu kontraktu.
Stop pierwszy przy remisie w jednej świecy; luka za stopem = wypełnienie po otwarciu; koniec po 30 dniach od wejścia (zamknięcie ostatniej świecy).
Koszt: taker 0,06% x2 + poślizg (domyślnie 0,3% na stronę) liczone od ceny i mnożone przez dźwignię.
Dane: data/perpnew (fetch_perp_new.py). Uruchom: python3 -I newperp.py > results_newperp.txt"""
import json, math, os, glob
import numpy as np, pandas as pd
LEV = 5; TGT = 0.20; FEE = 0.0006; SLIP = float(os.environ.get('SLIP', 0.003)); HOLD = 30 * 86400000
MIN = 60000; DAY = 86400000
OFFS = [('5 min', 5 * MIN), ('1 h', 60 * MIN), ('4 h', 240 * MIN), ('24 h', DAY), ('3 dni', 3 * DAY), ('7 dni', 7 * DAY)]
STOPS = [('stop 5%', 0.05), ('stop 10%', 0.10), ('bez stopu (likwidacja ~19%)', 0.19)]

spot = {x['baseCoin']: int(x['openTime']) for x in json.load(open('/tmp/spot_usdt.json'))}
cont = {x['symbol']: x for x in json.load(open('/tmp/perp_contracts.json'))}

def load(sym):
    a = pd.read_csv(f'data/perpnew/{sym}_5m.csv'); b = pd.read_csv(f'data/perpnew/{sym}_1h.csv')
    a = a[a['q'] > 0].sort_values('t'); b = b[b['q'] > 0].sort_values('t')
    if len(a) < 20 or len(b) < 50: return None
    t_open = int(a['t'].iloc[0])
    t7 = t_open + 7 * DAY
    b7 = b[b['t'] >= t7]
    if len(b7) == 0: return None
    T7 = int(b7['t'].iloc[0])
    p = pd.concat([a[a['t'] < T7], b7]).reset_index(drop=True)
    return dict(sym=sym, t_open=t_open, t=p['t'].values, o=p['o'].values, h=p['h'].values, l=p['l'].values, c=p['c'].values,
                end=int(p['t'].iloc[-1]), first=float(a['o'].iloc[0]))

coins = []
for f in sorted(glob.glob('data/perpnew/*_5m.csv')):
    s = os.path.basename(f)[:-7]
    d = load(s)
    if not d: continue
    base = cont[s]['baseCoin']; ds = None
    if base in spot: ds = (d['t_open'] - spot[base]) / DAY
    d['grp'] = 'brak spot' if ds is None else ('start razem ze spotem (±1 dzień)' if abs(ds) <= 1 else ('perp przed spotem' if ds < -1 else 'perp po spocie (stara moneta)'))
    d['newlist'] = d['grp'] in ('start razem ze spotem (±1 dzień)', 'perp przed spotem')
    d['month'] = pd.to_datetime(d['t_open'], unit='ms').strftime('%Y-%m'); d['year'] = int(d['month'][:4])
    coins.append(d)

def trade(d, off, direction, stop):
    te = d['t_open'] + off
    i0 = np.searchsorted(d['t'], te)
    if i0 >= len(d['t']) - 2: return None
    entry = d['o'][i0]
    t = d['t']; hi = d['h'][i0:]; lo = d['l'][i0:]; op = d['o'][i0:]; cl = d['c'][i0:]; tt = t[i0:]
    inh = tt < t[i0] + HOLD
    n = int(inh.sum())
    if n < 2: return None
    hi, lo, op, cl, tt = hi[:n], lo[:n], op[:n], cl[:n], tt[:n]
    if direction == 'short':
        adv = hi >= entry * (1 + stop); fav = lo <= entry * (1 - TGT)
        sfill = np.maximum(op, entry * (1 + stop)); tfill = entry * (1 - TGT)
        sg = -1
    else:
        adv = lo <= entry * (1 - stop); fav = hi >= entry * (1 + TGT)
        sfill = np.minimum(op, entry * (1 - stop)); tfill = entry * (1 + TGT)
        sg = 1
    ia = int(np.argmax(adv)) if adv.any() else n + 1
    ifv = int(np.argmax(fav)) if fav.any() else n + 1
    if ia <= ifv and ia < n + 1: exitp = sfill[ia]; kind = 'stop'; tx = tt[ia]
    elif ifv < n + 1: exitp = tfill; kind = 'cel'; tx = tt[ifv]
    else:
        if d['end'] < t[i0] + HOLD - 2 * 3600000: return None   # niepełne dane, brak rozstrzygnięcia
        exitp = cl[-1]; kind = 'czas'; tx = tt[-1]
    pnl = sg * (exitp / entry - 1)
    cost = 2 * FEE + 2 * SLIP
    return dict(ret=LEV * (pnl - cost) * 100, kind=kind, hours=(tx - t[i0]) / 3600000, entry=entry, ret_first=entry / d['first'] - 1)

def clt(vals, groups):
    s = pd.DataFrame({'x': vals, 'g': groups}).dropna()
    if len(s) < 8: return float('nan')
    m = s['x'].mean(); e = s['x'] - m; gs = e.groupby(s['g']).sum()
    se = math.sqrt((gs ** 2).sum()) / len(s)
    return m / se if se > 0 else float('nan')


# ---------------------------------------------------------------- warianty wyjścia (short po +24 h na NOWYCH kontraktach) ----
class V:
    def __init__(s, name, tp1=None, f1=0.5, tp2=None, after='orig', trail=None, trail_start=False):
        s.name = name; s.tp1 = tp1; s.f1 = f1; s.tp2 = tp2; s.after = after; s.trail = trail; s.trail_start = trail_start

def sim(d, off, stop, v):
    te = d['t_open'] + off
    i0 = int(np.searchsorted(d['t'], te))
    if i0 >= len(d['t']) - 2: return None
    t = d['t']; entry = float(d['o'][i0])
    tt = t[i0:]; n = int((tt < t[i0] + HOLD).sum())
    if n < 2: return None
    hi = d['h'][i0:i0 + n]; lo = d['l'][i0:i0 + n]; op = d['o'][i0:i0 + n]; cl = d['c'][i0:i0 + n]; tt = tt[:n]
    stop_px = entry * (1 + stop); low = entry; rem = 1.0; pnl = 0.0; tp1_done = False; kind = None; tx = tt[-1]
    tp1_px = entry * (1 - v.tp1) if v.tp1 is not None else None
    tp2_px = entry * (1 - v.tp2) if v.tp2 is not None else None
    for k in range(n):
        h = hi[k]; l = lo[k]
        if h >= stop_px:                                      # stop pierwszy przy remisie, luka = otwarcie
            fill = max(op[k], stop_px); pnl += rem * (entry - fill) / entry; rem = 0.0; kind = 'stop'; tx = tt[k]; break
        if tp1_px is not None and not tp1_done and l <= tp1_px:
            pnl += v.f1 * (entry - tp1_px) / entry; rem -= v.f1; tp1_done = True
        if tp2_px is not None and l <= tp2_px:
            pnl += rem * (entry - tp2_px) / entry; rem = 0.0; kind = 'cel'; tx = tt[k]; break
        if l < low: low = l
        if v.trail is not None and (v.trail_start or (tp1_done and v.after == 'trail')):
            stop_px = min(stop_px, low * (1 + v.trail))
        if tp1_done and v.after == 'be': stop_px = min(stop_px, entry)
    if rem > 0:
        pnl += rem * (entry - cl[-1]) / entry; kind = 'czas'
    ret = LEV * (pnl - 2 * (FEE + SLIP)) * 100
    return dict(ret=ret, kind=kind, tp1=tp1_done, hours=(tx - t[i0]) / 3600000, open_end=(d['end'] < t[i0] + HOLD - 2 * 3600000 and kind == 'czas'))

VARS = [
 V('A  stały cel 20% ceny (=+100% depozytu), cały — jak wcześniej', tp2=0.20),
 V('B  stały cel 10% ceny (=+50% depozytu), cały', tp2=0.10),
 V('C  stały cel 15% ceny, cały', tp2=0.15),
 V('D  stały cel 30% ceny, cały', tp2=0.30),
 V('E  bez celu, tylko stop początkowy, trzymaj do 30 dni', ),
 V('F  cały trailing 10% od dołka, bez celu', trail=0.10, trail_start=True),
 V('G  cały trailing 5% od dołka, bez celu', trail=0.05, trail_start=True),
 V('H  cały trailing 15% od dołka, bez celu', trail=0.15, trail_start=True),
 V('I  50% przy 10%, reszta cel 20%, stop zostaje', tp1=0.10, f1=0.5, tp2=0.20),
 V('J  50% przy 10%, reszta cel 20%, stop na wejście', tp1=0.10, f1=0.5, tp2=0.20, after='be'),
 V('K  50% przy 10%, reszta trailing 10%, bez celu', tp1=0.10, f1=0.5, after='trail', trail=0.10),
 V('L  50% przy 10%, reszta trailing 5%, bez celu', tp1=0.10, f1=0.5, after='trail', trail=0.05),
 V('M  50% przy 10%, reszta trailing 10%, cel 30%', tp1=0.10, f1=0.5, tp2=0.30, after='trail', trail=0.10),
 V('N  20% przy 10%, reszta cel 20%, stop zostaje', tp1=0.10, f1=0.2, tp2=0.20),
 V('O  20% przy 10%, reszta trailing 10%, bez celu', tp1=0.10, f1=0.2, after='trail', trail=0.10),
 V('P  50% przy 5%, reszta cel 20%, stop na wejście', tp1=0.05, f1=0.5, tp2=0.20, after='be'),
 V('Q  50% przy 5%, reszta trailing 10%, bez celu', tp1=0.05, f1=0.5, after='trail', trail=0.10),
 V('R  50% przy 2% (=10% depozytu), reszta cel 20%, stop na wejście', tp1=0.02, f1=0.5, tp2=0.20, after='be'),
]
sel = [c for c in coins if c['newlist']]
OFF = DAY

def runv(v, stop, universe=None):
    rows = []
    for d in (universe or sel):
        r = sim(d, OFF, stop, v)
        if r: r['sym'] = d['sym']; r['month'] = d['month']; r['year'] = d['year']; rows.append(r)
    return pd.DataFrame(rows)

def summary(name, df, base=None, stop=0.10):
    R1 = stop * LEV * 100                                   # -1R = strata całego stopu (w % depozytu)
    w = df[df.ret > 0].ret; l = df[df.ret <= 0].ret
    k = df['kind'].value_counts(normalize=True) * 100
    s = (f"  {name:62s} n={len(df):3d} śr. {df.ret.mean():+6.1f}% (t {clt(df.ret, df.month):4.1f}) śr. R {df.ret.mean()/R1:+5.2f}  mediana {df.ret.median():+6.1f}%  "
         f"zysk>0 {100*(df.ret>0).mean():3.0f}%  śr.zysk {w.mean() if len(w) else 0:+5.0f}%  śr.strata {l.mean() if len(l) else 0:+5.0f}%  TP1 {100*df.tp1.mean():3.0f}%  "
         f"stop {k.get('stop',0):3.0f}%  cel {k.get('cel',0):3.0f}%  czas {k.get('czas',0):3.0f}%  trzyma śr. {df.hours.mean()/24:4.1f} d")
    if base is not None:
        m = df.merge(base[['sym', 'ret']], on='sym', suffixes=('', '_b')); dd = m.ret - m.ret_b
        s += f"   różnica do A {dd.mean():+5.1f} pp (t {clt(dd, m.month):4.1f})"
    return s

print(f'Kontrakty NOWE (start razem ze spotem lub przed): {len(sel)}; wejście SHORT po 24 h od startu kontraktu; dźwignia {LEV}x; koszt = 2x{FEE*100:.2f}% prowizji + 2x{SLIP*100:.2f}% poślizgu (od ceny, razy dźwignia) na całą pozycję; maks. {HOLD//DAY} dni.')
print('Ruchy w % CENY (razy 5 = % depozytu). Stop pierwszy przy remisie w świecy, luka za stopem po otwarciu. Po TP1 stop zostaje, idzie na wejście (BE) albo za dołkiem (trailing, tylko w dół). -1R = pełny stop.')
for stop in (0.10, 0.05):
    print('\n' + '=' * 200); print(f'STOP POCZĄTKOWY {stop*100:.0f}% (−1R = −{stop*LEV*100:.0f}% depozytu)'); print('=' * 200)
    base = runv(VARS[0], stop)
    for v in VARS:
        df = base if v is VARS[0] else runv(v, stop)
        print(summary(v.name, df, base if v is not VARS[0] else None, stop))
    print(f'  (transakcje, które skończyły się marked-to-market, bo dane kontraktu kończą się przed 30 dniem: ' + ', '.join(f'{v.name[:1]}={int(runv(v, stop).open_end.sum())}' for v in VARS if v.name[0] in 'AEFK') + ')')

# ------------------------------------------------ ile monet osiąga dany spadek ceny (od wejścia po 24 h, do 30 dni) ----
print('\n' + '=' * 200); print('Ile NOWYCH kontraktów osiąga spadek ceny o X% od wejścia (short po 24 h): bez stopu / zanim cena pójdzie +10% / zanim cena pójdzie +5%'); print('=' * 200)
LV = [0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50]
resu = {k: [] for k in ('bez', 's10', 's5')}
for d in sel:
    te = d['t_open'] + OFF; i0 = int(np.searchsorted(d['t'], te))
    if i0 >= len(d['t']) - 2: continue
    entry = d['o'][i0]; tt = d['t'][i0:]; n = int((tt < d['t'][i0] + HOLD).sum())
    hi = d['h'][i0:i0 + n]; lo = d['l'][i0:i0 + n]
    for key, stp in (('bez', None), ('s10', 0.10), ('s5', 0.05)):
        ia = int(np.argmax(hi >= entry * (1 + stp))) if stp is not None and (hi >= entry * (1 + stp)).any() else n + 1
        row = []
        for x in LV:
            fv = lo <= entry * (1 - x)
            ifv = int(np.argmax(fv)) if fv.any() else n + 1
            row.append(ifv < n + 1 and ifv < ia)            # stop pierwszy przy remisie → ifv musi być wcześniej niż ia
        resu[key].append(row)
print('  spadek ceny od wejścia:        ' + ''.join(f'{x*100:6.0f}%' for x in LV))
print('  (= zysk w % depozytu przy 5x:  ' + ''.join(f'{x*500:6.0f}%' for x in LV) + ')')
for key, nm in (('bez', 'bez stopu (kiedykolwiek w 30 dni)'), ('s10', 'zanim cena pójdzie +10% (stop 10%)'), ('s5', 'zanim cena pójdzie +5% (stop 5%)')):
    a = np.array(resu[key]); print(f'  {nm:34s}' + ''.join(f'{100*a[:,j].mean():6.0f}%' for j in range(len(LV))) + f'   (n = {len(a)})')
print('  Bez przewagi (martyngał) szansa dojścia do spadku X przed stopem S wynosiłaby S/(S+X), np. 10% przed +10%: 50%, 20% przed +10%: 33%, 30% przed +10%: 25%.')

# ------------------------------------------------ konto 200 USD: 10 części po 20 USD depozytu ----
print('\n' + '=' * 200); print('Konto 200 USD: depozyt = ułamek aktualnego kapitału na transakcję (10% = 20 USD z 200), 120 transakcji (3 lata po 40; sekwencyjnie, bez nakładania pozycji), bootstrap 5000 ścieżek; stop 10%'); print('=' * 200)
rng = np.random.default_rng(5)
def acct(rets, mf, n=120, paths=5000, start=200.0):
    fin = []; touch = 0; ruin = 0
    for _ in range(paths):
        e = start; hit = False
        for r in rng.choice(rets, n):
            e *= 1 + mf * r / 100.0
            if e >= 10000: hit = True
            if e < 20: e = 0; break
        fin.append(e); touch += hit; ruin += e < 20
    f = np.array(fin)
    return np.median(f), np.percentile(f, 10), np.percentile(f, 90), 100 * touch / paths, 100 * ruin / paths, 100 * np.mean(f < start)
for v in [VARS[0], VARS[8], VARS[9], VARS[10], VARS[5]]:
    rets = runv(v, 0.10).ret.values
    for hair, hn in ((0.0, 'wynik z próby'), (8.5, 'minus 8,5 pp na transakcję (połowa przewagi A, ostrożnie)')):
        print(f'  [{v.name[:62]}] {hn}: średnio {rets.mean()-hair:+.1f}% depozytu')
        for mf in (0.05, 0.10, 0.20):
            m, p10, p90, tch, rn, bl = acct(rets - hair, mf)
            print(f'      depozyt {mf*100:3.0f}% kapitału: mediana {m:7.0f} USD (p10 {p10:6.0f}, p90 {p90:8.0f}), dotyka 10 tys. {tch:4.1f}%, ruina {rn:4.1f}%, poniżej startu {bl:3.0f}%')


# ------------------------------------------------ ile nowych listingów miesięcznie i funding najnowszych ----
print('\n' + '=' * 200); print('Tempo nowych listingów (kontrakty NOWE z danymi) i funding najnowszych'); print('=' * 200)
cnt = pd.Series([c['month'] for c in sel]).value_counts().sort_index()
print('  liczba NOWYCH kontraktów wg miesiąca startu (ostatnie 17 miesięcy): ' + ', '.join(f'{m}:{n}' for m, n in cnt.tail(17).items()))
print(f'  ostatnie 12 miesięcy w próbie: {int(cnt.tail(12).sum())} kontraktów = {cnt.tail(12).sum()/12:.1f} miesięcznie; ostatnie 5 miesięcy: {int(cnt.tail(5).sum())} = {cnt.tail(5).sum()/5:.1f} miesięcznie (kontrakty z listopada–grudnia nie mają jeszcze 50 godzin danych lub 24 h od startu)')
import urllib.request, urllib.parse, time
now_ms = int(pd.Timestamp('2026-12-10').value // 10**6)
rec = [c for c in sel if c['t_open'] > now_ms - 90 * DAY]
print(f'  NOWE kontrakty, których funding jest jeszcze dostępny w API (ostatnie 90 dni): {len(rec)}')
for c in rec:
    rows = {}
    for page in range(1, 6):
        q = urllib.parse.urlencode({'symbol': c['sym'], 'productType': 'usdt-futures', 'pageSize': 100, 'pageNo': page})
        try: j = json.load(urllib.request.urlopen('https://api.bitget.com/api/v2/mix/market/history-fund-rate?' + q, timeout=20))
        except Exception as e: print('   błąd API', e); break
        d = j.get('data') or []
        if not d: break
        for x in d: rows[int(x['fundingTime'])] = float(x['fundingRate'])
        time.sleep(0.1)
    ts = sorted(rows)
    sr = pd.Series([rows[t] for t in ts], index=ts)
    w = sr[(sr.index >= c['t_open'] + DAY) & (sr.index < c['t_open'] + 12 * DAY)]
    per_day = len(w) / 11.0
    print(f"   {c['sym']}: doby 1–11 po starcie {len(w)} wypłat ({per_day:.0f}/dobę), średnia {100*w.mean():+.4f}% na wypłatę, min {100*w.min():+.4f}%, max {100*w.max():+.4f}%; "
          f"short płaci/dostaje średnio {100*w.mean()*per_day*LEV:+.1f}% depozytu na dobę (minus = płaci)")
