import pickle, numpy as np, itertools, time, json, datetime as dt
from bt import simulate
S, SIG = pickle.load(open('sig.pkl', 'rb'))
Y25 = int(dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000); Y26 = int(dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
SETS = {'SW (swing H4)': lambda g: g['sw'], 'SW + RV≥2 (swing wolumenowy)': lambda g: g['swrv'], 'POI (strefa jak we wskaźniku)': lambda g: g['poi'],
        'POI ×2+ (połączone)': lambda g: g['poin'] >= 2, 'POI z RV≥3': lambda g: g['poirv3'], 'SW ∩ POI (nakładają się)': lambda g: g['sw'] and g['poi'],
        'SW+RV ∩ POI': lambda g: g['swrv'] and g['poi'], 'dowolna strefa (baza)': lambda g: True}
def stats(tr):
    if len(tr) < 20: return None
    R = np.array([x['R'] for x in tr]); wk = np.array([x['t'] // (7 * 86400000) for x in tr])
    m = R.mean(); u = R - m; se = np.sqrt(sum(u[wk == w].sum() ** 2 for w in np.unique(wk))) / len(R)
    return dict(n=len(R), mean=m, t=m / se if se > 0 else 0, win=np.mean(R > 0) * 100, hold=np.mean([x['hold'] for x in tr]))
def run(setf, trend, buf, mgmt, first, mirror=False, syms=None):
    tr = []
    for sym, sg in SIG.items():
        if syms and sym not in syms: continue
        f = [g for g in sg if g['t'] >= Y25 and setf(g) and (g['trend'] or not trend) and (g['first'] or not first)]
        tr += simulate(S[sym], f, buf, mgmt, mirror)
    return tr
def split(tr): return [x for x in tr if x['t'] < Y26], [x for x in tr if x['t'] >= Y26]
def fmt(s): return '   -   ' if not s else f"N{s['n']:5d} {s['mean']:+.3f}R t{s['t']:+4.1f} w{s['win']:3.0f}%"
res = []; t0 = time.time()
for (nm, f), trend, buf, mgmt, first in itertools.product(SETS.items(), (False, True), (0.001, 0.005), ('tp2', 'tp3', 'half'), (False, True)):
    tr = run(f, trend, buf, mgmt, first); a, b = split(tr)
    res.append(dict(set=nm, trend=trend, buf=buf, mgmt=mgmt, first=first, all=stats(tr), y25=stats(a), y26=stats(b)))
print('kombinacji', len(res), 'czas', round(time.time() - t0), 's')
pickle.dump(res, open('grid.pkl', 'wb'))
def line(r): return f"{r['set']:30} trend={'z' if r['trend'] else 'bez'} bufor={r['buf']*100:.1f}% {r['mgmt']:4} {'1.retest' if r['first'] else 'każdy  '} | cała {fmt(r['all'])} | 2025 {fmt(r['y25'])} | 2026 {fmt(r['y26'])}"
print('\n== SPECYFIKACJA WĘŻA v4 (bufor 0,1%, TP 2R, każdy retest): wszystkie zbiory, z filtrem EMA50 H4 i bez')
for r in res:
    if r['buf'] == 0.001 and r['mgmt'] == 'tp2' and not r['first']: print(line(r))
print('\n== TOP 12 wg 2025 (N 2025 >= 400), wynik 2026 obok:')
c = [r for r in res if r['y25'] and r['y25']['n'] >= 400 and r['y26']]
for r in sorted(c, key=lambda r: -r['y25']['mean'])[:12]: print(line(r))
print('\n== NAJGORSZE 5 wg 2025:')
for r in sorted(c, key=lambda r: r['y25']['mean'])[:5]: print(line(r))
