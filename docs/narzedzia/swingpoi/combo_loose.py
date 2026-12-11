"""Luźniejsze progi: ile podzbiorów (1–2 filtry) ma skuteczność >=THR w obu połowach i ile >=35% na całej próbie (N>=30); vs tasowanie."""
import pickle, numpy as np, sys
import wf_trig as w
TP = 4; T = pickle.load(open('trig_of.pkl', 'rb')); F = [w.feats(x) for x in T]; names = list(F[0].keys())
isA = np.array([x['t'] < w.SPLIT for x in T]); hit = np.array([x[f'g{TP}'] >= TP - 1e-9 for x in T], float); netr = np.array([w.net(x, TP) for x in T])
masks = []
for nm in names:
    v = np.array([f[nm] for f in F]); ok = ~np.isnan(v); vals = v[ok]
    if len(np.unique(vals)) < 2: continue
    if set(np.unique(vals)) <= {0.0, 1.0}: masks += [(f'{nm}=1', ok & (v == 1)), (f'{nm}=0', ok & (v == 0))]
    else: m = np.median(vals); masks += [(f'{nm}>med', ok & (v > m)), (f'{nm}<=med', ok & (v <= m))]
subs = [(n1, m1) for n1, m1 in masks] + [(n1 + ' & ' + n2, m1 & m2) for i, (n1, m1) in enumerate(masks) for (n2, m2) in masks[i + 1:] if n2.split('>')[0].split('<')[0].split('=')[0] != n1.split('>')[0].split('<')[0].split('=')[0]]
M = np.array([m for _, m in subs]); print('podzbiorów', len(subs))
def stats(h):
    a = M & isA; b = M & ~isA
    na, nb = a.sum(1), b.sum(1); ha = (a * h).sum(1) / np.maximum(na, 1) * 100; hb = (b * h).sum(1) / np.maximum(nb, 1) * 100; ht = ((M * h).sum(1) / np.maximum(M.sum(1), 1)) * 100
    return na, nb, ha, hb, ht, M.sum(1)
na, nb, ha, hb, ht, nt = stats(hit)
for thr in (25, 30, 35):
    ok = (na >= 15) & (nb >= 15) & (ha >= thr) & (hb >= thr); print(f'>= {thr}% w OBU połowach (N>=15 w każdej): {ok.sum()}')
ok = (nt >= 30) & (ht >= 35); print('>=35% na całej próbie (N>=30):', ok.sum())
rng = np.random.default_rng(2); c = {25: [], 30: [], 35: [], 'all35': []}
for i in range(30):
    h = hit[rng.permutation(len(hit))]; a_, b_, ha_, hb_, ht_, nt_ = stats(h)
    for thr in (25, 30, 35): c[thr].append(((a_ >= 15) & (b_ >= 15) & (ha_ >= thr) & (hb_ >= thr)).sum())
    c['all35'].append(((nt_ >= 30) & (ht_ >= 35)).sum())
print('losowo (średnio): obie połowy >=25%:', np.mean(c[25]), ' >=30%:', np.mean(c[30]), ' >=35%:', np.mean(c[35]), ' | cała próba >=35%:', np.mean(c['all35']))
best = sorted([(ht[i], nt[i], subs[i][0], na[i], ha[i], nb[i], hb[i]) for i in range(len(subs)) if nt[i] >= 30], reverse=True)[:6]
print('najlepsze na całej próbie (N>=30):')
for b in best: print(f'   {b[2]:45} N{b[1]} {b[0]:.0f}% | I: N{b[3]} {b[4]:.0f}% | II: N{b[5]} {b[6]:.0f}%')
