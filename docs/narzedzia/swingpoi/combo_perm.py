"""Czy istnieją podzbiory (1 lub 2 filtry, mediany z całej próby) z skutecznością >=35% w OBU połowach roku? Porównanie z losowym tasowaniem wyników (ile takich podzbiorów powstaje przypadkiem)."""
import pickle, itertools, numpy as np, sys
import wf_trig as w
TP = int(sys.argv[1]) if len(sys.argv) > 1 else 4; MINN = 15
T = pickle.load(open('trig_of.pkl', 'rb')); F = [w.feats(x) for x in T]; names = list(F[0].keys())
isA = np.array([x['t'] < w.SPLIT for x in T])
hit = np.array([x[f'g{TP}'] >= TP - 1e-9 for x in T], float); netr = np.array([w.net(x, TP) for x in T])
masks = []
for nm in names:
    v = np.array([f[nm] for f in F]); ok = ~np.isnan(v); vals = v[ok]
    if len(np.unique(vals)) < 2: continue
    if set(np.unique(vals)) <= {0.0, 1.0}: masks += [(f'{nm}=1', ok & (v == 1)), (f'{nm}=0', ok & (v == 0))]
    else:
        m = np.median(vals); masks += [(f'{nm}>med', ok & (v > m)), (f'{nm}<=med', ok & (v <= m))]
def count(hit_, netr_):
    res = []
    for (n1, m1) in masks:
        for (n2, m2) in [('', np.ones(len(T), bool))] + masks:
            if n2 and n2 <= n1: continue
            m = m1 & m2; a = m & isA; b = m & ~isA
            if a.sum() < MINN or b.sum() < MINN: continue
            ha, hb = hit_[a].mean() * 100, hit_[b].mean() * 100
            if ha >= 35 and hb >= 35: res.append((n1 + (' & ' + n2 if n2 else ''), a.sum(), ha, b.sum(), hb, netr_[a].mean(), netr_[b].mean()))
    return res
real = count(hit, netr); nsub = len(masks) * (len(masks) + 1) // 2
print(f'cel {TP}R | podzbiorów (1–2 filtry) ocenianych ~{nsub}; z skutecznością >=35% w OBU połowach (N>={MINN} w każdej): {len(real)}')
for r in sorted(real, key=lambda r: -min(r[2], r[4]))[:8]: print(f"   {r[0]:42} I: N{r[1]} {r[2]:.0f}% {r[5]:+.2f}R | II: N{r[3]} {r[4]:.0f}% {r[6]:+.2f}R")
rng = np.random.default_rng(1); cnts = []
# tasowanie wyników (par hit, netr) między wyzwoleniami z zachowaniem struktury cech
for i in range(40):
    p = rng.permutation(len(T)); cnts.append(len(count(hit[p], netr[p])))
print('po losowym przetasowaniu wyników: średnio', np.mean(cnts), 'podzbiorów >=35% w obu połowach (min', min(cnts), ', max', max(cnts), ')')
