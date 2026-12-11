"""Test: short/long na świeżo otwartych kontraktach perpetual USDT (Bitget), dźwignia 5x, cel +100% depozytu (ruch ceny 20% w naszą stronę).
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

def run(sel, off, direction, stop, rule=None):
    rows = []
    for d in sel:
        dr = direction
        r0 = None
        if rule in ('follow', 'fade'):
            te = d['t_open'] + off; i0 = np.searchsorted(d['t'], te)
            if i0 >= len(d['t']) - 2: continue
            m = d['o'][i0] / d['first'] - 1
            up = m > 0
            dr = ('long' if up else 'short') if rule == 'follow' else ('short' if up else 'long')
        r = trade(d, off, dr, stop)
        if r: r['month'] = d['month']; r['sym'] = d['sym']; r['year'] = d['year']; rows.append(r)
    return pd.DataFrame(rows)

def line(name, df):
    if len(df) < 8: return f"  {name:44s} n={len(df):3d} (za mało)"
    k = df['kind'].value_counts(normalize=True) * 100
    return (f"  {name:44s} n={len(df):3d}  cel {k.get('cel', 0):4.0f}%  stop {k.get('stop', 0):4.0f}%  czas {k.get('czas', 0):4.0f}%  "
            f"średnia {df['ret'].mean():+6.1f}%  mediana {df['ret'].median():+6.1f}%  t={clt(df['ret'], df['month']):5.1f}  "
            f"do celu mediana {df.loc[df['kind']=='cel','hours'].median() if (df['kind']=='cel').any() else float('nan'):5.0f} h")

print(f"Kontrakty z danymi: {len(coins)}  (start razem ze spotem {sum(c['grp'].startswith('start') for c in coins)}, perp przed spotem {sum(c['grp']=='perp przed spotem' for c in coins)}, "
      f"po spocie {sum(c['grp'].startswith('perp po') for c in coins)}, brak spot {sum(c['grp']=='brak spot' for c in coins)})")
print(f"Dźwignia {LEV}x, cel +100% depozytu = ruch ceny {TGT*100:.0f}% w naszą stronę; koszt = 2x{FEE*100:.2f}% prowizji + 2x{SLIP*100:.2f}% poślizgu (od ceny, razy dźwignia); maks. {HOLD//DAY} dni od wejścia.")
print("Wynik w % depozytu (marży). Uczciwa szansa trafienia celu 20% przed stopem 10% bez przewagi ≈ 33%, przed stopem 5% ≈ 20%, przed likwidacją 19% ≈ 49%.")

UNI = [('NOWE (start razem ze spotem lub przed)', [c for c in coins if c['newlist']]),
       ('STARE (perp po spocie)', [c for c in coins if c['grp'].startswith('perp po')]),
       ('WSZYSTKIE', coins)]
for uname, sel in UNI:
    print('\n' + '=' * 150); print(f'{uname}: {len(sel)} kontraktów'); print('=' * 150)
    for sname, sv in STOPS:
        print(f'--- {sname} ---')
        for oname, off in OFFS:
            s = run(sel, off, 'short', sv); l = run(sel, off, 'long', sv)
            print(f'[wejście +{oname}]')
            print(line('SHORT', s)); print(line('LONG', l))
            if len(s) > 8 and len(l) > 8:
                m = s.merge(l, on='sym', suffixes=('_s', '_l'))
                dv = (m['ret_s'] - m['ret_l']) / 2
                print(f"  {'wartość dodana shorta vs losowy kierunek':44s} n={len(m):3d}  średnia {dv.mean():+6.1f}%  t={clt(dv, m['month_s']):5.1f}")

print('\n' + '=' * 150); print('Reguły kierunku (NOWE kontrakty): FOLLOW = idź za ruchem od pierwszej ceny, FADE = odwrotnie; stop 10%'); print('=' * 150)
sel = [c for c in coins if c['newlist']]
for oname, off in OFFS[1:]:
    for rule in ('follow', 'fade'):
        print(line(f'wejście +{oname}, {rule}', run(sel, off, None, 0.10, rule)))

print('\n' + '=' * 150); print('Po pierwszej dobie (wejście +24 h), NOWE kontrakty, wg ruchu od pierwszej ceny; stop 10%'); print('=' * 150)
for bn, lo_, hi_ in [('wzrost >= +20%', 0.20, 9), ('płasko (-20%..+20%)', -0.20, 0.20), ('spadek <= -20%', -9, -0.20)]:
    s = run(sel, DAY, 'short', 0.10); l = run(sel, DAY, 'long', 0.10)
    s = s[(s['ret_first'] >= lo_) & (s['ret_first'] < hi_)]; l = l[(l['ret_first'] >= lo_) & (l['ret_first'] < hi_)]
    print(f'[{bn}]'); print(line('SHORT', s)); print(line('LONG', l))

print('\n' + '=' * 150); print('Podział na okresy (NOWE kontrakty, wejście +24 h, stop 10%)'); print('=' * 150)
for yn, cond in [('start 2023-2024', lambda c: c['year'] <= 2024), ('start 2025-2026', lambda c: c['year'] >= 2025)]:
    ss = [c for c in sel if cond(c)]
    print(f'[{yn}: {len(ss)} kontraktów]'); print(line('SHORT', run(ss, DAY, 'short', 0.10))); print(line('LONG', run(ss, DAY, 'long', 0.10)))

print('\n' + '=' * 150); print('Czułość na poślizg (NOWE, SHORT, wejście +24 h, stop 10%): średnia % depozytu'); print('=' * 150)
for sl in [0.0, 0.001, 0.003, 0.01, 0.02]:
    SLIP = sl; s = run(sel, DAY, 'short', 0.10)
    print(f'  poślizg {sl*100:.1f}% na stronę: średnia {s["ret"].mean():+6.1f}%  cel {100*(s["kind"]=="cel").mean():4.0f}%')

print('\n' + '=' * 150); print('Konto 200 USD: SHORT na NOWYCH kontraktach, wejście +24 h, stop 10%, dźwignia 5x; wynik transakcji w R (stop = -1R = -50% depozytu); bootstrap 5000 ścieżek'); print('=' * 150)
SLIP = 0.003
tr = run(sel, DAY, 'short', 0.10)
R = (tr['ret'] / 50.0).values
print(f"  transakcji w próbie {len(R)}, średnie R {R.mean():+.2f}, trafność {100*(tr['kind']=='cel').mean():.0f}%, wygrana ≈ {R[R>0].mean():+.2f}R, strata ≈ {R[R<0].mean():+.2f}R")
rng = np.random.default_rng(7)
def sim(Rv, f, n, paths=5000, start=200.0):
    fin = []; touch = 0; ruin = 0; minq = []
    for _ in range(paths):
        e = start; hit = False
        for r in rng.choice(Rv, n):
            e *= (1 + f * r)
            if e >= 10000: hit = True
            if e < 10: e = 0; break
        fin.append(e); touch += hit; ruin += e < 20
    fin = np.array(fin)
    return np.median(fin), np.percentile(fin, 10), np.percentile(fin, 90), 100 * touch / paths, 100 * ruin / paths, 100 * np.mean(fin < start)
for label, Rv in [('wynik z próby', R), ('z potrąceniem 0,17R na transakcję (ostrożnie, bo najlepszy z wielu testów)', R - 0.17), ('z potrąceniem 0,34R (połowa przewagi znika... cała znika)', R - 0.34)]:
    print(f'  [{label}]  średnie R {Rv.mean():+.2f}')
    for n, nm in [(40, '1 rok, 40 transakcji'), (120, '3 lata, 120 transakcji')]:
        for f in [0.025, 0.05, 0.10, 0.20]:
            m, p10, p90, tch, rn, below = sim(Rv, f, n)
            print(f'    {nm}, ryzyko {f*100:4.1f}% konta: mediana {m:8.0f} USD (p10 {p10:6.0f}, p90 {p90:8.0f}), dotyka 10 tys. {tch:4.1f}%, ruina (<20 USD) {rn:4.1f}%, poniżej startu {below:4.0f}%')
