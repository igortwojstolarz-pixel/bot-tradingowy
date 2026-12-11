import inspect, numpy as np, bt
src = inspect.getsource(bt.simulate).replace("kfin = {'tp2': 2, 'tp3': 3, 'half': 3}[mgmt]", "kfin = float(mgmt[2:]) if mgmt[:2] == 'tp' else 3.0").replace('def simulate', 'def sim_k')
ns = dict(bt.__dict__); exec(src, ns); sim_k = ns['sim_k']
def stats(tr):
    if len(tr) < 5: return None
    R = np.array([x['R'] for x in tr]); G = np.array([x['gross'] for x in tr]); wk = np.array([x['t'] // (7 * 86400000) for x in tr])
    m = R.mean(); u = R - m; se = np.sqrt(sum(u[wk == w].sum() ** 2 for w in np.unique(wk))) / len(R)
    return dict(n=len(R), mean=m, gross=G.mean(), t=m / se if se > 0 else 0.0, win=np.mean(R > 0) * 100)
def fmt(s): return '  -  ' if not s else f"N{s['n']:4d} {s['mean']:+.2f}R (brutto {s['gross']:+.2f}) t{s['t']:+4.1f} w{s['win']:3.0f}%"
