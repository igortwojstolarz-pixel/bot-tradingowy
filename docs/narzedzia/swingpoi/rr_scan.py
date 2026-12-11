import pickle, inspect, numpy as np, datetime as dt, bt
src = inspect.getsource(bt.simulate).replace("kfin = {'tp2': 2, 'tp3': 3, 'half': 3}[mgmt]", "kfin = float(mgmt[2:])").replace('def simulate', 'def sim_k')
ns = dict(bt.__dict__); exec(src, ns); sim_k = ns['sim_k']
S, SIG = pickle.load(open('sig.pkl', 'rb'))
Y25 = int(dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
SETS = {'dowolna strefa': lambda g: True, 'swing H4': lambda g: g['sw'], 'POI': lambda g: g['poi'], 'swing ∩ POI': lambda g: g['sw'] and g['poi'], 'swing+RV ∩ POI': lambda g: g['swrv'] and g['poi']}
for nm, f in SETS.items():
    for trend in (False, True):
        for mirror in (False, True):
            row = []
            for k in (0.5, 1, 2, 3, 5, 7):
                tr = []
                for sym, sg in SIG.items():
                    fl = [g for g in sg if g['t'] >= Y25 and f(g) and (g['trend'] or not trend)]
                    tr += sim_k(S[sym], fl, 0.001, 'tp' + str(k), mirror)
                R = np.array([x['R'] for x in tr]); G = np.array([x['gross'] for x in tr])
                row.append(f"{k}R: w{np.mean(G >= k - 1e-9) * 100:4.0f}% {R.mean():+.2f}R")
            print(f"{nm:15} {'z trendem' if trend else 'bez     '} {'LUSTRO' if mirror else 'normal'} N{len(tr):5d} | " + ' | '.join(row))
