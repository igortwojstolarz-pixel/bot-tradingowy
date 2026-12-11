import json, pickle, time
from zones import *
from bt import *
data = json.load(open('h1.json')); t0 = time.time(); S = {}; SIG = {}
for sym, rows in data.items():
    s1, sg = build_signals(sym, rows); S[sym] = s1; SIG[sym] = sg
    print(sym, len(sg), 'sygnałów', round(time.time() - t0), 's', flush=True)
pickle.dump((S, SIG), open('sig.pkl', 'wb'))
