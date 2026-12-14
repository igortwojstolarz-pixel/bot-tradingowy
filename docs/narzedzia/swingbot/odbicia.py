"""Tryb "odbicia" (bot btc_touch_e): pomiar siły odbić. KAŻDE dotknięcie ważnej strefy to osobna papierowa transakcja, wiele naraz, bez konta.
Wejście, stop i numer dotknięcia z touch.py (every=True). Trzy równe części pozycji z celami cele_r (domyślnie 1R, 2R, 3R), stop się nie rusza, limit hold_hours.
Gdy w jednej świecy M15 padły stop i cel, liczy się stop. Liczone ze świec M15, więc przerwy w działaniu niczego nie gubią. Wyniki w <bot>/odbicia.csv.
Ten tryb nie ma pozycji w state.json, więc polecenia nadzorcy go nie dotyczą."""
import os, csv
import numpy as np
from . import engine as E, touch as TOUCH

FIELDS = ['id', 't', 'wejscie', 'kierunek', 'interwal', 'strefa_dol', 'strefa_gora', 'dotkniecie', 'cena_wejscia', 'stop', 'ryzyko_pct', 'na_zywo',
          'cele', 'wynik', 'wyjscie', 'mfe_R', 'R_brutto', 'R_netto']

def signals(cfg, h1, m15, absorb_cache):
    """wszystkie dotknięcia z okna świec; przy kilku strefach w tej samej świecy i kierunku zostaje ta o największym udziale absorpcji"""
    s1 = E.arrays(h1); s4 = E.resample(s1, 4); m = E.arrays(m15); t_start = int(m['t'][0])
    def absorb(t0, k, low, up):
        r = absorb_cache.get(f'{k}:{t0}'); return tuple(r) if r else None
    ev = [e for e in E.build_marks(s1, 1, absorb, cfg['thr'], cfg['group']) + E.build_marks(s4, 4, absorb, cfg['thr'], cfg['group']) if e[0] >= t_start]
    trs = TOUCH.touch_triggers(m, ev, E.trend_fn_from_h1(s1), cfg['buf'], cfg['rmin'], cfg['rmax'], life=cfg['zone_life_days'] * 96, tfset=tuple(cfg['tfset']), every=True)
    best = {}
    for x in trs:
        k = (x['t'], x['d'])
        if k not in best or x['share'] > best[k]['share']: best[k] = x
    return [best[k] for k in sorted(best)], m

def walk(m, t_in, d, entry, stop, targets, hold_ms, step=E.MIN15):
    """przebieg jednej transakcji po świecach M15 od t_in: (trafione cele, MFE w R, wynik brutto w R, rodzaj wyjścia albo '', czas wyjścia albo None)"""
    T = m['t']; r = abs(entry - stop); n = len(targets); hit = 0; mfe = 0.0; last = entry
    def total(px): return (sum(targets[:hit]) + (n - hit) * d * (px - entry) / r) / n
    for k in range(int(np.searchsorted(T, t_in)), len(T)):
        o, h, l, c = m['o'][k], m['h'][k], m['l'][k], m['c'][k]; t_end = int(T[k]) + step; last = c
        if (l <= stop) if d > 0 else (h >= stop):
            return hit, mfe, total(min(o, stop) if d > 0 else max(o, stop)), 'stop', t_end
        mfe = max(mfe, float(((h - entry) if d > 0 else (entry - l)) / r))
        while hit < n and ((h >= entry + targets[hit] * r) if d > 0 else (l <= entry - targets[hit] * r)): hit += 1
        if hit == n: return hit, mfe, sum(targets) / n, 'cel', t_end
        if t_end - t_in >= hold_ms: return hit, mfe, total(c), 'czas', t_end
    return hit, mfe, total(last), '', None

def load(path):
    return list(csv.DictReader(open(path, encoding='utf-8'))) if os.path.exists(path) else []

def save(path, rows):
    with open(path + '.tmp', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    os.replace(path + '.tmp', path)

def update(cfg, path, h1, m15, absorb_cache, since, iso):
    """dopisuje nowe dotknięcia i dolicza otwarte; zwraca (nowe na żywo, zamknięte na żywo) do dziennika"""
    rows = {r['id']: r for r in load(path)}; trs, m = signals(cfg, h1, m15, absorb_cache); targets = cfg['cele_r']; new = []; done = []
    for x in trs:
        key = f"{x['t']}:{x['d']}"
        if key in rows: continue
        rows[key] = dict(id=key, t=x['t'], wejscie=iso(x['t']), kierunek='long' if x['d'] > 0 else 'short', interwal=x['tf'], strefa_dol=round(x['zbot'], 1), strefa_gora=round(x['ztop'], 1),
                         dotkniecie=x['nt'], cena_wejscia=round(x['entry'], 1), stop=round(x['stop'], 1), ryzyko_pct=round(x['risk'] * 100, 3), na_zywo=int(x['t'] >= since),
                         cele=0, wynik='', wyjscie='', mfe_R=0.0, R_brutto=0.0, R_netto=0.0)
        if x['t'] >= since: new.append(rows[key])
    t0 = int(m['t'][0])
    for r in rows.values():
        if r['wynik'] or int(r['t']) < t0: continue
        d = 1 if r['kierunek'] == 'long' else -1; entry = float(r['cena_wejscia']); stop = float(r['stop'])
        hit, mfe, gross, kind, t_out = walk(m, int(r['t']), d, entry, stop, targets, cfg['hold_hours'] * E.H)
        r.update(cele=hit, wynik=kind, wyjscie=iso(t_out) if t_out else '', mfe_R=round(mfe, 2), R_brutto=round(gross, 3), R_netto=round(gross - cfg['fee_rt'] * entry / abs(entry - stop), 3))
        if kind and int(r['na_zywo']): done.append(r)
    save(path, sorted(rows.values(), key=lambda r: (int(r['t']), r['kierunek'])))
    return new, done

def summary(rows):
    """siła odbić z zamkniętych transakcji, wg numeru dotknięcia: N, % które doszły do 1R / 2R / 3R, średni wynik netto w R"""
    closed = [r for r in rows if r['wynik']]
    def stat(label, v):
        n = len(v)
        return dict(grupa=label, n=n, p1=round(100 * sum(int(r['cele']) >= 1 for r in v) / n) if n else None, p2=round(100 * sum(int(r['cele']) >= 2 for r in v) / n) if n else None,
                    p3=round(100 * sum(int(r['cele']) >= 3 for r in v) / n) if n else None, r=round(sum(float(r['R_netto']) for r in v) / n, 2) if n else None)
    out = [stat(str(k), [r for r in closed if int(r['dotkniecie']) == k]) for k in (1, 2, 3, 4)]
    out.append(stat('5+', [r for r in closed if int(r['dotkniecie']) >= 5])); out.append(stat('razem', closed))
    live = [r for r in closed if int(r['na_zywo'])]
    if live: out.append(stat('w tym na żywo', live))
    return out
