"""Sprawdzenie zgodności silnika swingbota z testami badawczymi (Wynik 8/10): te same strefy (700 BTC, realna absorpcja z pamięci podręcznej footprintu),
te same wyzwolenia CHoCH M15. Uruchamiać z katalogu danych badawczych (h1.json, m15.json, fp_btc.pkl): PYTHONPATH=<narzedzia> python3 check_equivalence.py <katalog_swingpoi> <fp_btc.pkl>"""
import sys, os, json, pickle, datetime as dt, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from swingbot import engine as E
wd, fpp = sys.argv[1], sys.argv[2]; os.chdir(wd); sys.path.insert(0, wd)
FP = pickle.load(open(fpp, 'rb')); BIN = 5.0; H = E.H
def absorb(t0, k, low, up):
    bid = ask = tb = ta = 0.0
    for j in range(k):
        f = FP.get(int(t0) + j * H)
        if not f or 'miss' in f: return None
        m = (f['bins'] * BIN + BIN / 2 >= low[0]) & (f['bins'] * BIN + BIN / 2 <= low[1]); bid += float(f['bid'][m].sum())
        m = (f['bins'] * BIN + BIN / 2 >= up[0]) & (f['bins'] * BIN + BIN / 2 <= up[1]); ask += float(f['ask'][m].sum())
        tb += float(f['bid'].sum() + f['ask'].sum())
    return bid, ask, tb
s1 = E.arrays(json.load(open('h1.json'))['BTCUSDT']); s4 = E.resample(s1, 4); m15 = E.arrays(json.load(open('m15.json')))
ev = E.build_marks(s1, 1, absorb) + E.build_marks(s4, 4, absorb); trend = E.trend_fn_from_h1(s1)
tr = E.triggers(m15, ev, trend, buf=0.001, stop_mode='low')
mine = {(x['t'], x['d']): x for x in tr}
import m15_trig as mt
ref = mt.collect(buf=0.001); refd = {(x['t'], x['d']): x for x in ref}
print('znaczniki swingu: moje', len(ev), '| badawcze', len(mt.EV))
print('wyzwolenia: swingbot', len(tr), '| badania (m15_trig)', len(ref))
common = set(mine) & set(refd); print('wspólne', len(common), '| tylko swingbot', len(set(mine) - set(refd)), '| tylko badania', len(set(refd) - set(mine)))
bad = [(k, mine[k]['risk'], refd[k]['risk']) for k in common if abs(mine[k]['risk'] - refd[k]['risk']) > 1e-9 or mine[k]['trend'] != refd[k]['trend']]
print('różnice ryzyka/trendu w wspólnych:', len(bad)); print(bad[:3])
for k in ('ab', 'share', 'srcrv', 'age_h', 'nt', 'pen', 'wait', 'vrat', 'body', 'rngatr', 'lvdist', 'room'):
    rk = {'age_h': 'age'}.get(k, k); mx = max(abs(mine[c][k] - refd[c][rk]) for c in common) if common else None; print(f'  maks. różnica cechy {k}: {mx}')
