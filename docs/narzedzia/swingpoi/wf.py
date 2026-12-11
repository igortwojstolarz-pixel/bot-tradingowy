"""Walk-forward: filtr wybierany (próg = mediana) na jednej połowie 2026, sprawdzany na drugiej. Wynik R2 = średnia R netto przy celu 2R, każdy sygnał osobno."""
import pickle, sys, numpy as np, datetime as dt
T = pickle.load(open('sig_table.pkl', 'rb'))
SPLIT = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
def feats(x):
    f = dict(risk=x['risk'], ab=x['ab'], share=x['share'], srcrv=x['srcrv'], tfk=float(x['tfk']), nz=float(x['nz']), age=float(x['age']), touched=float(x['touched']),
             trend=float(x['trend']), sigrv=x['sigrv'], width=x['width'], clpos=x['clpos'] if x['d'] > 0 else 1 - x['clpos'], body=x['body'], long=float(x['d'] > 0))
    for k in ('dlt', 'absz', 'zvol', 'dlt_z'):
        f[k] = x[k] * (x['d'] if k in ('dlt', 'dlt_z') else 1) if k in x else float('nan')
    return f
def mean(rows, key='R2'):
    v = [r[key] for r in rows if r[key] is not None]
    return (len(v), float(np.mean(v)) if v else float('nan'), float(np.std(v) / np.sqrt(len(v))) if len(v) > 1 else float('nan'))
def run(T, train_is_A=True, verbose=True):
    A = [x for x in T if x['t'] < SPLIT]; B = [x for x in T if x['t'] >= SPLIT]
    tr, te = (A, B) if train_is_A else (B, A)
    names = [k for k in feats(T[0]).keys()]
    res = []
    for nm in names:
        vals = np.array([feats(x)[nm] for x in tr if feats(x)[nm] == feats(x)[nm]])
        if len(np.unique(vals)) < 2: continue
        thr = np.median(vals)
        for side in ('>', '<='):
            cond = (lambda v: v > thr) if side == '>' else (lambda v: v <= thr)
            f_tr = [x for x in tr if feats(x)[nm] == feats(x)[nm] and cond(feats(x)[nm])]; f_te = [x for x in te if feats(x)[nm] == feats(x)[nm] and cond(feats(x)[nm])]
            if len(f_tr) < 25 or len(f_te) < 25: continue
            res.append((nm, side, thr, mean(f_tr), mean(f_te), mean(f_te, 'R1'), mean(f_te, 'R3')))
    return tr, te, res
if __name__ == '__main__':
    for train_is_A in (True, False):
        tr, te, res = run(T, train_is_A)
        print(f"\n=== wybór na {'I połowie (do 30.06)' if train_is_A else 'II połowie (od 01.07)'}, test na {'II' if train_is_A else 'I'} połowie | baza: trening N{mean(tr)[0]} {mean(tr)[1]:+.2f}R, test N{mean(te)[0]} {mean(te)[1]:+.2f}R (SE {mean(te)[2]:.2f})")
        res.sort(key=lambda r: -r[3][1])
        print('filtr (próg = mediana z treningu) | trening N, R2 | TEST N, R2 (R1 / R3)')
        for nm, side, thr, a, b, b1, b3 in res: print(f"  {nm:7} {side:2} {thr:10.4g} | N{a[0]:4d} {a[1]:+.2f} | N{b[0]:4d} {b[1]:+.2f} ({b1[1]:+.2f} / {b3[1]:+.2f})")
        top = res[:5]; print(f"  → 5 najlepszych z treningu: średnia na teście {np.mean([r[4][1] for r in top]):+.2f}R; wszystkich filtrów {len(res)}, dodatnich na teście {sum(r[4][1] > 0 for r in res)}; korelacja trening–test {np.corrcoef([r[3][1] for r in res], [r[4][1] for r in res])[0,1]:+.2f}")
