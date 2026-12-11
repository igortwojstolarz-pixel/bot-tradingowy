"""Walk-forward filtrów dla wyzwoleń CHoCH M15 (cel TP): wybór na jednej połowie 2026, ocena na drugiej i odwrotnie. Wynik: skuteczność (doszło do celu) i średnia R netto (koszt 0,18% + funding long)."""
import pickle, sys, datetime as dt, numpy as np
SPLIT = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
COST, FUND8 = 0.0018, 0.0001
def feats(x):
    f = {k: float(x[k]) for k in ('d', 'tf', 'trend', 'risk', 'width', 'ab', 'share', 'srcrv', 'age', 'nt', 'pen', 'wait', 'vrat', 'body', 'rngatr', 'spike', 'imp', 'lvdist', 'room')}
    f['asia'] = float(x['hour'] < 8); f['eu'] = float(8 <= x['hour'] < 13); f['us'] = float(13 <= x['hour'] < 21)
    for k in ('dlt4', 'dlt1', 'zabs4', 'zshare4', 'zabs1', 'vol4'):
        f[k] = float(x[k]) if k in x and x[k] == x[k] else float('nan')
    return f
def net(x, tp):
    return x[f'g{tp}'] - COST / x['risk'] - (FUND8 * x[f'h{tp}'] / 32 / x['risk'] if x['d'] > 0 else 0.0)
def summ(rows, tp):
    if not rows: return (0, float('nan'), float('nan'))
    return (len(rows), float(np.mean([x[f'g{tp}'] >= tp - 1e-9 for x in rows]) * 100), float(np.mean([net(x, tp) for x in rows])))
def run(T, tp, min_n=25, only=None):
    A = [x for x in T if x['t'] < SPLIT]; B = [x for x in T if x['t'] >= SPLIT]; out = []
    for direction, (tr, te) in (('I→II', (A, B)), ('II→I', (B, A))):
        names = list(feats(T[0]).keys()); res = []
        for nm in names:
            vals = np.array([feats(x)[nm] for x in tr if feats(x)[nm] == feats(x)[nm]])
            if len(vals) < 2 * min_n or len(np.unique(vals)) < 2: continue
            binary = set(np.unique(vals)) <= {0.0, 1.0}
            cuts = [(nm, '=1', lambda v: v == 1), (nm, '=0', lambda v: v == 0)] if binary else [(nm, '>med', None), (nm, '<=med', None)]
            thr = np.median(vals)
            for nm_, side, fn in cuts:
                if fn is None: fn = (lambda v, t=thr: v > t) if side == '>med' else (lambda v, t=thr: v <= t)
                ftr = [x for x in tr if feats(x)[nm] == feats(x)[nm] and fn(feats(x)[nm])]; fte = [x for x in te if feats(x)[nm] == feats(x)[nm] and fn(feats(x)[nm])]
                if len(ftr) < min_n or len(fte) < min_n: continue
                res.append((nm, side, thr if not binary else None, summ(ftr, tp), summ(fte, tp)))
        out.append((direction, summ(tr, tp), summ(te, tp), res))
    return out
def report(T, tp, title=''):
    print(f'\n##### {title} cel {tp}R: wyzwoleń {len(T)}')
    for direction, btr, bte, res in run(T, tp):
        res.sort(key=lambda r: -r[3][1])
        print(f"\n=== wybór {direction.split('→')[0]} → test {direction.split('→')[1]} | baza trening N{btr[0]} skuteczność {btr[1]:.0f}% netto {btr[2]:+.2f}R | baza test N{bte[0]} skuteczność {bte[1]:.0f}% netto {bte[2]:+.2f}R")
        print('filtr | TRENING N, skut., netto | TEST N, skut., netto')
        for nm, side, thr, a, b in res[:12]: print(f"  {nm:7} {side:6} {'' if thr is None else f'{thr:9.4g}'} | N{a[0]:4d} {a[1]:3.0f}% {a[2]:+.2f}R | N{b[0]:4d} {b[1]:3.0f}% {b[2]:+.2f}R")
        top = res[:5]
        print(f"  -> 5 najlepszych (wg skuteczności na treningu): test średnio skut. {np.mean([r[4][1] for r in top]):.0f}%, netto {np.mean([r[4][2] for r in top]):+.2f}R | filtrów {len(res)}, z testem skut.>=35% i netto>0: {sum(1 for r in res if r[4][1] >= 35 and r[4][2] > 0)} | korelacja skut. trening-test {np.corrcoef([r[3][1] for r in res], [r[4][1] for r in res])[0,1]:+.2f}")
if __name__ == '__main__':
    T = pickle.load(open(sys.argv[1] if len(sys.argv) > 1 else 'trig.pkl', 'rb'))
    for tp in (4, 5, 7): report(T, tp)
