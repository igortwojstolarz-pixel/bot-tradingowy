"""Test H2: po gwałtownym ruchu 4H na altcoinie — czy zmiana OI w tej świecy różnicuje zwrot w następnych godzinach?
Zasady ustalone przed obejrzeniem wyników: terciele OI z pierwszej połowy zdarzeń (chronologicznie) stosowani do obu połówek;
błędy standardowe skupione po dniu zdarzenia; koszt rundy 0,72% (prowizje 0,12% + poślizg 0,6%)."""
import json, sys, numpy as np
from events import build, H
from chd_oi import load, key

def clustered(y, X, cl):
    """OLS z odpornymi na klastry błędami (CR1)."""
    X = np.asarray(X, float); y = np.asarray(y, float)
    b = np.linalg.lstsq(X, y, rcond=None)[0]; u = y - X @ b
    XtXi = np.linalg.inv(X.T @ X); meat = np.zeros((X.shape[1],) * 2)
    for g in np.unique(cl):
        m = cl == g; s = X[m].T @ u[m]; meat += np.outer(s, s)
    G = len(np.unique(cl)); n, k = X.shape
    V = XtXi @ meat @ XtXi * (G / (G - 1)) * ((n - 1) / (n - k))
    return b, np.sqrt(np.diag(V))

def prep(th, c):
    ev = build(th); rows = []
    for e in ev:
        t0 = e['t0']
        a = c.get(key(e['sym'], t0 - H)); b = c.get(key(e['sym'], t0 + 3 * H))
        if not a or not b or 'miss' in a or 'miss' in b: continue
        if a['t1'] < t0 - 120_000 or b['t1'] < t0 + 4 * H - 120_000: continue   # plik z dziurą w godzinie
        if a['oi1'] <= 0: continue
        e = dict(e); e['oi'] = b['oi1'] / a['oi1'] - 1; e['day'] = t0 // (24 * H); rows.append(e)
    return rows

def report(rows, label, cut=None):
    rows = sorted(rows, key=lambda e: e['t0'])
    if len(rows) < 30: print(label, 'N =', len(rows), '— za mało'); return
    half = len(rows) // 2
    q1, q2 = np.quantile([e['oi'] for e in rows[:half]], [1 / 3, 2 / 3])
    print(f'\n== {label}: N={len(rows)}, terciele OI (pierwsza połowa) {q1*100:+.1f}% / {q2*100:+.1f}%')
    for part, rr in (('całość', rows), ('1. połowa', rows[:half]), ('2. połowa', rows[half:])):
        lo = [e for e in rr if e['oi'] <= q1]; mid = [e for e in rr if q1 < e['oi'] < q2]; hi = [e for e in rr if e['oi'] >= q2]
        print(f' [{part}] N: niski OI {len(lo)}, środek {len(mid)}, wysoki OI {len(hi)}')
        for k in (1, 3, 6, 12):
            line = f'   {k*4:>2}h  '
            for nm, g in (('niski', lo), ('środek', mid), ('wysoki', hi)):
                if len(g) < 5: line += f'{nm}: -  '; continue
                v = np.array([e[f'f{k}'] - e[f'b{k}'] for e in g]) * 100   # nadwyżka nad BTC
                _, se = clustered(v, np.ones((len(v), 1)), np.array([e['day'] for e in g]))
                line += f'{nm}: {v.mean():+6.2f}% (t {v.mean()/se[0]:+5.1f})   '
            # różnica wysoki - niski
            g = lo + hi
            if len(lo) >= 5 and len(hi) >= 5:
                y = np.array([e[f'f{k}'] - e[f'b{k}'] for e in g]) * 100
                X = np.column_stack([np.ones(len(g)), [1 if e in hi else 0 for e in g]])
                b, se = clustered(y, X, np.array([e['day'] for e in g]))
                line += f'| wysoki−niski: {b[1]:+5.2f} pp (t {b[1]/se[1]:+4.1f})'
            print(line)

if __name__ == '__main__':
    th = float(sys.argv[1]); c = load(); rows = prep(th, c)
    print('zdarzeń z kompletem OI:', len(rows), 'z', len(build(th)))
    report([e for e in rows if e['dir'] > 0], f'POMPY ≥ +{th*100:.0f}% w 4H (zwrot po wejściu na otwarciu następnej świecy, nadwyżka nad BTC)')
    report([e for e in rows if e['dir'] < 0], f'ZRZUTY ≤ −{th*100:.0f}% w 4H')
