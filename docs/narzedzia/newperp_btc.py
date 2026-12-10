"""Filtr BTC dla shortów/longów na nowych kontraktach perp Bitget (rozszerzenie newperp.py). Uruchom: python3 -I newperp_btc.py > results_newperp_btc.txt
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


# ---------------------------------------------------------------- filtr BTC ----
def btc_series(tf, period_ms):
    b = pd.read_csv(f'data/BTCUSDT_{tf}.csv').sort_values('t').reset_index(drop=True)
    b['close_time'] = b['t'] + period_ms
    for n in (20, 50): b[f'ema{n}'] = b['c'].ewm(span=n, adjust=False).mean()
    return b
H4 = 4 * 3600000
B4 = btc_series('4H', H4); B1 = btc_series('1D', DAY)

def state(b, te, kind):
    """Stan BTC w chwili te, tylko z zamkniętych świec. True = w górę, False = w dół."""
    i = int(np.searchsorted(b['close_time'].values, te, side='right')) - 1   # ostatnia świeca z close_time <= te
    if i < 60: return None
    r = b.iloc[i]
    if kind == 'candle': return bool(r['c'] > r['o'])
    if kind == 'ema20': return bool(r['c'] > r['ema20'])
    if kind == 'ema50': return bool(r['c'] > r['ema50'])
    if kind == 'ret':   # zwrot z ok. 7 dni (D1: 7 świec; H4: 42 świece)
        k = 7 if len(b) and b['close_time'].iloc[1] - b['close_time'].iloc[0] > 3600000 * 5 else 42
        return bool(r['c'] > b['c'].iloc[i - k])
    return None

FILTERS = [('H4: ostatnia świeca zielona', B4, 'candle'),
           ('H4: cena nad EMA20', B4, 'ema20'),
           ('H4: cena nad EMA50', B4, 'ema50'),
           ('H4: wzrost z 7 dni', B4, 'ret'),
           ('D1: ostatnia świeca zielona', B1, 'candle'),
           ('D1: cena nad EMA20', B1, 'ema20'),
           ('D1: cena nad EMA50', B1, 'ema50'),
           ('D1: wzrost z 7 dni', B1, 'ret')]

def table(sel, off, stop):
    """Dla każdej monety: wynik shorta i longa + stan BTC w chwili wejścia."""
    rows = []
    for d in sel:
        s = trade(d, off, 'short', stop); l = trade(d, off, 'long', stop)
        if not s or not l: continue
        te = d['t_open'] + off; i0 = np.searchsorted(d['t'], te); te_real = int(d['t'][i0])
        row = dict(sym=d['sym'], month=d['month'], year=d['year'], s=s['ret'], l=l['ret'], ks=s['kind'], kl=l['kind'])
        for name, b, kind in FILTERS: row[name] = state(b, te_real, kind)
        rows.append(row)
    return pd.DataFrame(rows).dropna()

def summ(x, kinds, grp):
    if len(x) < 8: return f'n={len(x):3d} (za mało)'
    return f'n={len(x):3d}  cel {100*np.mean(kinds=="cel"):3.0f}%  średnia {x.mean():+6.1f}%  mediana {np.median(x):+6.1f}%  t={clt(x, grp):5.1f}'

def report(sel, off, stop, title):
    T = table(sel, off, stop)
    print(f'\n[{title}]   baza: n={len(T)}')
    print(f'  {"zawsze SHORT":38s} {summ(T.s, T.ks, T.month)}')
    print(f'  {"zawsze LONG":38s} {summ(T.l, T.kl, T.month)}')
    for name, _, _ in FILTERS:
        up = T[name].astype(bool); dn = ~up
        mixed = np.where(up, T.l, T.s)                       # reguła użytkownika: BTC w górę = long, w dół = short
        mk = np.where(up, T.kl, T.ks)
        diff = pd.Series(mixed - T.s.values, index=T.index)   # zysk/strata względem samego shorta
        print(f'  {name} — BTC w górę {100*up.mean():3.0f}% czasu')
        print(f'      {"short gdy BTC w dół":36s} {summ(T.s[dn], T.ks[dn], T.month[dn])}')
        print(f'      {"short gdy BTC w górę":36s} {summ(T.s[up], T.ks[up], T.month[up])}')
        print(f'      {"long gdy BTC w górę":36s} {summ(T.l[up], T.kl[up], T.month[up])}')
        print(f'      {"long gdy BTC w dół":36s} {summ(T.l[dn], T.kl[dn], T.month[dn])}')
        print(f'      {"REGUŁA: w górę=long, w dół=short":36s} {summ(pd.Series(mixed, index=T.index), mk, T.month)}   różnica do samego shorta {diff.mean():+5.1f}% (t={clt(diff, T.month):4.1f})')
    return T

sel = [c for c in coins if c['newlist']]
print('\n' + '=' * 150); print('FILTR BTC NA NOWYCH KONTRAKTACH (start razem ze spotem lub przed); wynik w % depozytu przy dźwigni 5x, cel +100% depozytu, stop 10% ceny'); print('=' * 150)
print('Stan BTC liczony w chwili wejścia wyłącznie z zamkniętych świec (bez zaglądania w przyszłość).')
for oname, off in [OFFS[3], OFFS[2], OFFS[1], OFFS[4]]:
    report(sel, off, 0.10, f'NOWE, wejście +{oname}, stop 10%')

print('\n' + '=' * 150); print('Odporność: wejście +24 h, inne stopy'); print('=' * 150)
for sn, sv in [('stop 5%', 0.05), ('bez stopu (likwidacja ~19%)', 0.19)]:
    report(sel, DAY, sv, f'NOWE, wejście +24 h, {sn}')

print('\n' + '=' * 150); print('Odporność: podział na okresy (wejście +24 h, stop 10%)'); print('=' * 150)
for yn, cond in [('start 2023-2024', lambda c: c['year'] <= 2024), ('start 2025-2026', lambda c: c['year'] >= 2025)]:
    report([c for c in sel if cond(c)], DAY, 0.10, f'NOWE {yn}')

print('\n' + '=' * 150); print('Kontrola: STARE kontrakty (perp po spocie), wejście +24 h, stop 10%'); print('=' * 150)
report([c for c in coins if c['grp'].startswith('perp po')], DAY, 0.10, 'STARE, wejście +24 h, stop 10%')

# ---------------------------------------------------------------- kontrola: czy różnica "short gdy BTC w górę" vs "w dół" to nie kilka miesięcy ----
print('\n' + '=' * 150); print('Kontrola różnicy: SHORT gdy BTC w górę minus SHORT gdy BTC w dół (NOWE, wejście +24 h, stop 10%); błąd liczony po miesiącach startu kontraktu'); print('=' * 150)
T = table(sel, DAY, 0.10)
rng2 = np.random.default_rng(11)
months = sorted(T['month'].unique())
print(f'  kontrakty rozłożone na {len(months)} miesięcy startu; największy miesiąc ma {T.groupby("month").size().max()} kontraktów')
for name in ['H4: cena nad EMA20', 'D1: cena nad EMA20', 'D1: cena nad EMA50', 'D1: ostatnia świeca zielona']:
    up = T[name].astype(bool)
    diff = T.s[up].mean() - T.s[~up].mean()
    bs = []
    for _ in range(4000):
        ms = rng2.choice(months, len(months))
        g = pd.concat([T[T.month == m] for m in ms])
        u = g[name].astype(bool)
        if u.sum() < 5 or (~u).sum() < 5: continue
        bs.append(g.s[u].mean() - g.s[~u].mean())
    bs = np.array(bs)
    print(f'  {name:32s} różnica {diff:+6.1f} pp   bootstrap po miesiącach: 90% przedział [{np.percentile(bs,5):+6.1f}; {np.percentile(bs,95):+6.1f}], różnica > 0 w {100*np.mean(bs>0):.0f}% prób')
# koncentracja: ile wyniku "short gdy BTC w górę" (D1 EMA20) pochodzi z 3 najlepszych miesięcy
up = T['D1: cena nad EMA20'].astype(bool)
g = T[up].groupby('month')['s'].agg(['sum', 'count']).sort_values('sum', ascending=False)
print(f"  D1 EMA20, short gdy BTC w górę: suma wyników {g['sum'].sum():.0f} pp; 3 najlepsze miesiące ({', '.join(g.index[:3])}) dają {g['sum'].iloc[:3].sum():.0f} pp; bez nich średnia {(g['sum'].iloc[3:].sum()/g['count'].iloc[3:].sum()):+.1f}% na transakcję (n={int(g['count'].iloc[3:].sum())})")
print('  rozkład po latach startu (short gdy BTC w górę / w dół, D1 EMA20):')
for y in sorted(T.year.unique()):
    a = T[(T.year == y) & up]; b = T[(T.year == y) & ~up]
    print(f'    {y}: w górę n={len(a):3d} śr. {a.s.mean() if len(a) else float("nan"):+6.1f}%   w dół n={len(b):3d} śr. {b.s.mean() if len(b) else float("nan"):+6.1f}%')
