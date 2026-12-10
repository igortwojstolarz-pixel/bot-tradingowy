"""Test filtra 90 dni na nowych monetach (Bitget SPOT, dzienne świece).
Dzień 0 = pierwsza świeca z obrotem. W dniu 90 (zamknięcie) mierzymy: zmianę od startu i żywotność (obrót).
Wejście = otwarcie dnia 91. Wynik = zmiana po 30/90/180/365 dniach od wejścia (po kosztach), vs BTC w tych samych dniach.
Dane: data/new (aktualnie notowane = ocaleni) + data/dead (wycofane, ale API jeszcze oddaje historię).
Uruchom: python3 -I newcoins.py > results_newcoins.txt"""
import os, glob, math, json, sys
import numpy as np, pandas as pd
DAY = 86400000
COST = float(os.environ.get('COST', 0.012))      # koszt w obie strony: prowizja 2x0.1% + poślizg ~1%
H = [30, 90, 180, 365]
STABLES = set('USDC USDD TUSD FDUSD DAI USD1 PYUSD EURI EURC USDE USDP BUSD UST USDJ GUSD LUSD FRAX USDX USDG RLUSD XUSD AUSD USDT0 USDS'.split())

def load(path):
    d = pd.read_csv(path)
    d = d[d['t'] > 0].drop_duplicates('t').sort_values('t').reset_index(drop=True)
    return d

btc = load('data/SPOT_BTCUSDT_1day.csv').set_index('t')
now_t = int(btc.index.max())

def coin_record(path, dead):
    sym = os.path.basename(path)[:-4]
    base = sym[:-4]
    if base in STABLES: return None
    d = load(path)
    d = d[d['q'] > 0] if 'q' in d else d[d['v'] > 0]
    if len(d) < 5: return None
    d = d.reset_index(drop=True)
    t0 = int(d['t'][0])
    # indeks dnia względem startu; luki (dni bez obrotu) wypełniamy ostatnią ceną
    n = int((d['t'].iloc[-1] - t0) // DAY) + 1
    idx = ((d['t'] - t0) // DAY).astype(int).values
    o = np.full(n, np.nan); c = np.full(n, np.nan); q = np.zeros(n)
    o[idx] = d['o'].values; c[idx] = d['c'].values; q[idx] = d['q'].values
    last = np.nan
    for i in range(n):
        if np.isnan(c[i]): c[i] = last; o[i] = last
        last = c[i]
    last_day = n - 1
    # czy dane kończą się na "teraz" (nie wycofana) czy wcześniej
    ended_early = (now_t - d['t'].iloc[-1]) > 4 * DAY
    return dict(sym=sym, dead=dead, t0=t0, o=o, c=c, q=q, n=n, ended=ended_early)

recs = []
for p in sorted(glob.glob('data/new/*USDT.csv')):
    r = coin_record(p, False)
    if r: recs.append(r)
for p in sorted(glob.glob('data/dead/*USDT.csv')):
    r = coin_record(p, True)
    if r: recs.append(r)
# tylko monety startujące od 2021-01-01
recs = [r for r in recs if r['t0'] >= 1609459200000]
print(f"Monety: {len(recs)}  (ocalałe {sum(not r['dead'] for r in recs)}, wycofane z historią {sum(r['dead'] for r in recs)})")

def btc_ret(t_entry_open_ms, h):
    """BTC: kupno na otwarciu dnia wejścia, sprzedaż na zamknięciu dnia wejścia+h-1... liczone po tej samej siatce czasu"""
    ts = btc.index.values
    i = np.searchsorted(ts, t_entry_open_ms)
    j = i + h
    if i >= len(ts) or j >= len(ts): return np.nan
    return btc['c'].iloc[j] / btc['o'].iloc[i] - 1

rows = []
for r in recs:
    n = r['n']; o, c, q = r['o'], r['c'], r['q']
    row = dict(sym=r['sym'], dead=r['dead'], t0=r['t0'], month=pd.to_datetime(r['t0'], unit='ms').strftime('%Y-%m'), days=n)
    row['reach90'] = n > 91 or (not r['ended'] and n > 91)
    # kupno na starcie: otwarcie dnia 1 (pierwszy dzień, który da się kupić po zobaczeniu listingu)
    start = o[1] if n > 1 else np.nan
    row['start'] = start
    if n <= 91 or np.isnan(start):
        row['filter'] = 'brak90'      # nie dożyła dnia 90 (wycofana lub za młoda)
        row['young'] = (not r['ended'])
        rows.append(row); continue
    ret90 = c[90] / start - 1
    qa = np.median(q[1:15]); qb = np.median(q[77:91])
    row['ret90'] = ret90; row['q_first'] = qa; row['q_last'] = qb
    row['alive'] = (qb >= 0.15 * qa) and (qb >= 20000)    # obrót w ostatnich 14 dniach >=15% początkowego i >=20 tys USDT dziennie
    entry = o[91]
    row['entry'] = entry
    for h in H:
        j = 91 + h                      # sprzedaż na zamknięciu dnia 91+h-1 => indeks 90+h
        jj = 90 + h
        if jj < n:
            row[f'r{h}'] = c[jj] / entry - 1
        elif r['ended']:
            row[f'r{h}'] = c[n - 1] / entry - 1          # wycofana: ostatnia cena z obrotem
            row[f'dead{h}'] = True
        else:
            row[f'r{h}'] = np.nan                         # za młoda, dane jeszcze nie sięgają
        # BTC w tym samym oknie
        tt = r['t0'] + 91 * DAY
        row[f'b{h}'] = btc_ret(tt, h)
        # zmiana od startu (kupno na listingu) do tego samego dnia
        if jj < n: row[f'L{h}'] = c[jj] / start - 1
        elif r['ended']: row[f'L{h}'] = c[n-1] / start - 1
        else: row[f'L{h}'] = np.nan
    rows.append(row)

df = pd.DataFrame(rows)
df.to_csv('data/newcoins_table.csv', index=False)
tested = df[df['filter'] != 'brak90'] if 'filter' in df else df
print(f"Dożyło dnia 90: {len(tested)} z {len(df)}; nie dożyło/za młode: {len(df)-len(tested)} (z tego wycofane przed dniem 90: {int(((df.get('filter')=='brak90') & ~df.get('young', False).astype(bool)).sum()) if 'filter' in df else 0})")

def bucket(x):
    if x <= -0.5: return '1 spadek >=50%'
    if x < 0.10: return '2 trzymał (-50%..+10%)'
    return '3 wzrost >=10%'
tested = tested.copy()
tested['bucket'] = tested['ret90'].map(bucket)

def cluster_t(x, groups):
    """t dla średniej z klastrami = miesiąc startu"""
    d = pd.DataFrame({'x': x, 'g': groups}).dropna()
    if len(d) < 5: return np.nan
    m = d['x'].mean(); e = d['x'] - m
    gs = e.groupby(d['g']).sum()
    se = math.sqrt((gs ** 2).sum()) / len(d)
    return m / se if se > 0 else np.nan

def summ(sub, h, label):
    r = sub[f'r{h}'].dropna()
    if len(r) < 8:
        return f"  {label:34s} h={h:3d}  n={len(r):3d} (za mało)"
    net = (1 + r) * (1 - COST) - 1                                   # koszt w obie strony (przybliżenie)
    ex = (sub[f'r{h}'] - sub[f'b{h}']).dropna()
    ex_net = ex - COST
    g = sub.loc[ex.index, 'month']
    tt = cluster_t(ex_net, g)
    return (f"  {label:34s} h={h:3d}  n={len(r):3d}  mediana {np.median(net)*100:+6.0f}%  średnia {net.mean()*100:+6.0f}%  "
            f"strata>=80% {np.mean(net<=-0.8)*100:3.0f}%  >=+100% {np.mean(net>=1.0)*100:3.0f}%  BTC {sub.loc[r.index, f'b{h}'].median()*100:+5.0f}%  "
            f"nadwyżka nad BTC (średnia) {ex_net.mean()*100:+6.0f}%  t={tt:5.1f}")

def block(df_, title):
    print('\n' + '=' * 130); print(title); print('=' * 130)
    print(f"Zbiór: n={len(df_)}; kubełki dnia 90: " + ', '.join(f"{k}: {v}" for k, v in df_['bucket'].value_counts().sort_index().items()))
    for h in H:
        print(f"-- horyzont +{h} dni od wejścia (dzień 91) --")
        print(summ(df_, h, 'WSZYSTKIE, które dożyły dnia 90'))
        print(summ(df_[df_['bucket'].str.startswith('1')], h, 'kubełek: spadek >=50%'))
        print(summ(df_[df_['bucket'].str.startswith('2')], h, 'kubełek: trzymał'))
        print(summ(df_[df_['bucket'].str.startswith('3')], h, 'kubełek: wzrost >=10%'))
        print(summ(df_[df_['alive']], h, 'FILTR: żywy obrót'))
        print(summ(df_[df_['alive'] & (df_['ret90'] > -0.5)], h, 'FILTR: żywy + nie spadł >=50%'))
        print(summ(df_[df_['alive'] & (df_['ret90'] >= 0.10)], h, 'FILTR: żywy + wzrost >=10%'))
        print(summ(df_[~df_['alive']], h, 'odrzucone: martwy obrót'))
        # kupno na starcie (bez filtra) dla porównania: te same monety, od dnia 1
        r = df_[f'L{h+90}'] if f'L{h+90}' in df_ else None

block(tested, 'A. WSZYSTKIE MONETY (ocalałe + wycofane z historią)')
block(tested[~tested['dead']], 'B. TYLKO OCALAŁE (aktualnie notowane) - obciążone przeżywalnością')
if tested['dead'].any():
    block(tested[tested['dead']], 'C. TYLKO WYCOFANE Z HISTORIĄ (próba mała i też niepełna)')

print('\n' + '=' * 130); print('D. Kupno NA STARCIE (otwarcie dnia 1, bez filtra) i trzymanie do dnia 91+h  (wszystkie monety startujące >= h+1 dni temu)'); print('=' * 130)
for h in [90, 180, 365, 455]:
    vals = []; bt = []; mo = []
    for r in recs:
        n = r['n']; o, c = r['o'], r['c']
        if n < 3: continue
        j = h
        if j < n: x = c[j] / o[1] - 1
        elif r['ended']: x = c[n-1] / o[1] - 1
        else: continue
        vals.append(x); mo.append(pd.to_datetime(r['t0'], unit='ms').strftime('%Y-%m'))
        bt.append(btc_ret(r['t0'] + DAY, j))
    vals = np.array(vals); bt = np.array(bt)
    net = (1 + vals) * (1 - COST) - 1
    ex = pd.Series(net - bt)
    print(f"  dzień {h:3d}: n={len(vals):3d} mediana {np.median(net)*100:+5.0f}%  średnia {net.mean()*100:+6.0f}%  strata>=80% {np.mean(net<=-0.8)*100:3.0f}%  strata>=50% {np.mean(net<=-0.5)*100:3.0f}%  "
          f">=+100% {np.mean(net>=1)*100:3.0f}%  BTC mediana {np.nanmedian(bt)*100:+5.0f}%  t(nadwyżka)={cluster_t(ex.values, pd.Series(mo)):.1f}")

print('\n' + '=' * 130); print('E. Rozkład wyniku +180 dni po wejściu, filtr "żywy + nie spadł >=50%" (po kosztach), kwantyle'); print('=' * 130)
sub = tested[tested['alive'] & (tested['ret90'] > -0.5)]
for h in H:
    r = sub[f'r{h}'].dropna()
    if len(r) >= 8:
        net = (1 + r) * (1 - COST) - 1
        print(f"  +{h:3d} dni n={len(r):3d}: " + '  '.join(f"p{p}={np.percentile(net, p)*100:+.0f}%" for p in [5, 10, 25, 50, 75, 90, 95]))

print('\n' + '=' * 130); print('F. Wg okresu startu (rok), filtr "żywy + nie spadł >=50%", horyzont +180 dni'); print('=' * 130)
tested['year'] = tested['month'].str[:4]
for y, g in tested.groupby('year'):
    s = g[g['alive'] & (g['ret90'] > -0.5)]
    print(summ(s, 180, f"start {y} (filtr)") + f"   [wszystkie z roku: n={len(g)}, mediana {np.nanmedian(((1+g['r180'].dropna())*(1-COST)-1))*100:+.0f}%]")

print('\n' + '=' * 130); print('G. Czułość na koszt (filtr "żywy + nie spadł >=50%", +180 dni, mediana/średnia po koszcie)'); print('=' * 130)
r = sub['r180'].dropna()
for cst in [0, 0.005, 0.012, 0.03, 0.06]:
    net = (1 + r) * (1 - cst) - 1
    print(f"  koszt {cst*100:.1f}%: mediana {np.median(net)*100:+.0f}%  średnia {net.mean()*100:+.0f}%")
