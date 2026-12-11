"""Odtworzenie historii wersji scalpingowej (strefy z M15, CHoCH na M5) i ocena jakości wejść: każde wyzwolenie liczone osobno (bez ograniczenia jednej pozycji),
porównanie z losowymi wejściami o tym samym kierunku i tym samym ryzyku (kontrola), wynik brutto i netto po kosztach, podział roku na połowy.
Uruchamianie: PYTHONPATH=<narzedzia> python3 replay_scalp.py <katalog_z_h1.json_m15.json_tf_5m.json>"""
import sys, os, json, datetime as dt, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from swingbot import engine as E, scalp as S
H = E.H; M5 = E.MIN5
SPLIT = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
TPS = (1.0, 1.5, 2.0, 3.0); HOLD = 72       # 72 świece M5 = 6 godzin; potem zamknięcie po cenie zamknięcia
FEE = (0.0, 0.0006, 0.0012, 0.0018)         # koszt okrężny w ułamku ceny: 0, maker/maker, taker/taker, z poślizgiem

def path_out(Tn, O, Hh, L, C, j0, d, ent, stop, risk, tps, hold=HOLD):
    """wynik w R brutto dla każdego celu z tps; stop przed celem w tej samej świecy, luka za stopem = otwarcie; po hold świecach wyjście po zamknięciu"""
    n = len(Tn); end = min(n, j0 + hold); res = {}
    open_tps = list(tps)
    for q in range(j0, end):
        hit_stop = (L[q] <= stop) if d > 0 else (Hh[q] >= stop)
        if hit_stop:
            px = min(O[q], stop) if d > 0 else max(O[q], stop); r = d * (px - ent) / risk
            for tp in open_tps: res[tp] = r
            return res
        for tp in list(open_tps):
            target = ent + d * tp * risk
            if (Hh[q] >= target) if d > 0 else (L[q] <= target):
                res[tp] = float(tp); open_tps.remove(tp)
        if not open_tps: return res
    q = end - 1; r = d * (C[q] - ent) / risk
    for tp in open_tps: res[tp] = r
    return res

def evaluate(trs, m5, hold=HOLD):
    Tn, O, Hh, L, C = m5['t'], m5['o'], m5['h'], m5['l'], m5['c']; rows = []
    idx = {int(t): k for k, t in enumerate(Tn)}
    for x in trs:
        j0 = idx.get(x['t'])
        if j0 is None: continue
        risk = abs(x['entry'] - x['stop']); res = path_out(Tn, O, Hh, L, C, j0, x['d'], x['entry'], x['stop'], risk, TPS, hold)
        rows.append(dict(t=x['t'], d=x['d'], trend=x['trend'], risk=x['risk'], res=res, j0=j0, ent=x['entry'], stop=x['stop']))
    return rows

def control(rows, m5, per=20, seed=1, hold=HOLD):
    """kontrola: ten sam kierunek i to samo ryzyko (w ułamku ceny), ale losowy moment w tych samych danych"""
    rng = np.random.default_rng(seed); Tn, O, Hh, L, C = m5['t'], m5['o'], m5['h'], m5['l'], m5['c']; n = len(Tn); out = []
    for r in rows:
        for _ in range(per):
            j0 = int(rng.integers(300, n - hold - 2)); ent = O[j0]; d = r['d']; stop = ent * (1 - d * r['risk']); risk = abs(ent - stop)
            out.append(dict(t=int(Tn[j0]), d=d, trend=r['trend'], risk=r['risk'], res=path_out(Tn, O, Hh, L, C, j0, d, ent, stop, risk, TPS, hold)))
    return out

def stats(rows, tp, fee):
    if not rows: return None
    g = np.array([x['res'][tp] for x in rows]); net = g - np.array([fee / x['risk'] for x in rows])
    win = np.mean([x['res'][tp] >= tp - 1e-9 for x in rows]) * 100; se = net.std() / np.sqrt(len(net)) if len(net) > 1 else float('nan')
    return dict(n=len(rows), win=win, gross=g.mean(), net=net.mean(), t=(net.mean() / se if se and se == se else 0.0))

def block(name, rows, ctrl):
    print(f'\n== {name}: N {len(rows)}, mediana ryzyka {np.median([x["risk"] for x in rows]) * 100:.2f}% ceny, koszt 0,18% = {np.median([0.0018 / x["risk"] for x in rows]):.2f}R na transakcję')
    for tp in TPS:
        br = 1 / (1 + tp) * 100; s = stats(rows, tp, 0.0); c = stats(ctrl, tp, 0.0); n12 = stats(rows, tp, 0.0012); n18 = stats(rows, tp, 0.0018)
        a = [x for x in rows if x['t'] < SPLIT]; b = [x for x in rows if x['t'] >= SPLIT]; sa = stats(a, tp, 0.0012); sb = stats(b, tp, 0.0012)
        print(f' cel {tp:>3}R (próg opłacalności {br:4.1f}%): trafione {s["win"]:4.1f}% | brutto {s["gross"]:+.3f}R (kontrola losowa {c["gross"]:+.3f}R, {c["win"]:4.1f}%) | netto 0,12% {n12["net"]:+.3f}R (t {n12["t"]:+.1f}) | netto 0,18% {n18["net"]:+.3f}R'
              + (f' | połowy netto 0,12%: I {sa["net"]:+.2f}R (N {sa["n"]}), II {sb["net"]:+.2f}R (N {sb["n"]})' if sa and sb else ''))

def line(rows, ctrl, tp=2.0, fee=0.0012):
    s = stats(rows, tp, fee); g = stats(rows, tp, 0.0); c = stats(ctrl, tp, 0.0)
    return f"N {s['n']:4d} | trafione {g['win']:4.1f}% (kontrola {c['win']:4.1f}%) | brutto {g['gross']:+.3f}R (kontrola {c['gross']:+.3f}R, różnica {g['gross'] - c['gross']:+.3f}R) | netto {fee * 100:.2f}% {s['net']:+.3f}R"

def fp_reference(wd, fpp, m15, s1):
    """odniesienie: wejścia swingowe (strefy H1/H4 z absorpcją >= 700 BTC, CHoCH M15) ocenione tą samą miarą (ścieżka M15, cele w R, kontrola losowa)"""
    import pickle
    FP = pickle.load(open(fpp, 'rb')); BIN = 5.0
    def absorb(t0, k, low, up):
        bid = ask = tb = 0.0
        for j in range(k):
            f = FP.get(int(t0) + j * H)
            if not f or 'miss' in f: return None
            m = (f['bins'] * BIN + BIN / 2 >= low[0]) & (f['bins'] * BIN + BIN / 2 <= low[1]); bid += float(f['bid'][m].sum())
            m = (f['bins'] * BIN + BIN / 2 >= up[0]) & (f['bins'] * BIN + BIN / 2 <= up[1]); ask += float(f['ask'][m].sum()); tb += float(f['bid'].sum() + f['ask'].sum())
        return bid, ask, tb
    s4 = E.resample(s1, 4); ev = E.build_marks(s1, 1, absorb) + E.build_marks(s4, 4, absorb)
    trs = E.triggers(m15, ev, E.trend_fn_from_h1(s1), buf=0.001, stop_mode='low')
    return trs

if __name__ == '__main__':
    wd = sys.argv[1]; fpp = sys.argv[2] if len(sys.argv) > 2 else None
    s1 = E.arrays(json.load(open(os.path.join(wd, 'h1.json')))['BTCUSDT']); s15 = E.arrays(json.load(open(os.path.join(wd, 'm15.json')))); m5 = E.arrays(json.load(open(os.path.join(wd, 'tf_5m.json'))))
    ev = S.zone_events(s15); trend = E.trend_fn_from_h1(s1); t_start = int(m5['t'][0])
    print(f'M15 {len(s15["t"])} świec, M5 {len(m5["t"])} świec ({dt.datetime.fromtimestamp(t_start / 1000, dt.timezone.utc):%Y-%m-%d} - {dt.datetime.fromtimestamp(m5["t"][-1] / 1000, dt.timezone.utc):%Y-%m-%d}), stref M15: {len(ev)}')
    trs = S.triggers(m5, [e for e in ev if e[0] >= t_start], trend)
    print(f'wyzwoleń M5: {len(trs)} (z trendem H4: {sum(1 for x in trs if x["trend"])}, długich {sum(1 for x in trs if x["d"] > 0)}, krótkich {sum(1 for x in trs if x["d"] < 0)}); ok. {len(trs) / ((m5["t"][-1] - t_start) / 86400000 / 30.4):.0f} miesięcznie')
    rows = evaluate(trs, m5); ctrl = control(rows, m5)
    block('wszystkie wyzwolenia', rows, ctrl)
    block('tylko zgodne z trendem H4', [x for x in rows if x['trend']], [c for c in ctrl if c['trend']])
    block('tylko przeciw trendowi H4', [x for x in rows if x['trend'] == 0], [c for c in ctrl if c['trend'] == 0])
    print('\n== wrażliwość na parametry (cel 2R, koszt 0,12%; wszystkie ustawienia z góry, bez wyboru najlepszego) ==')
    for rvm in (2.0, 3.0):
        evv = [e for e in S.zone_events(s15, rv_min=rvm) if e[0] >= t_start]
        for win, lb in ((6, 12), (12, 24), (24, 48)):
            for sm in ('low', 'zone'):
                tt = S.triggers(m5, evv, trend, window=win, lookback=lb, stop_mode=sm); rr = evaluate(tt, m5); cc = control(rr, m5)
                print(f' RV>={rvm:.0f} okno {win:2d} świec M5, CHoCH z {lb:2d} świec, stop {sm:4}: ' + line(rr, cc))
                rt = [x for x in rr if x['trend']]; ct = [c for c in cc if c['trend']]
                print(f'{"":58}z trendem H4: ' + line(rt, ct))
    if fpp:
        trs15 = fp_reference(wd, fpp, s15, s1); idx = {int(t): k for k, t in enumerate(s15['t'])}; rows15 = []
        for x in trs15:
            j0 = idx.get(x['t'])
            if j0 is None: continue
            risk = abs(x['entry'] - x['stop']); rows15.append(dict(t=x['t'], d=x['d'], trend=x['trend'], risk=x['risk'], res=path_out(s15['t'], s15['o'], s15['h'], s15['l'], s15['c'], j0, x['d'], x['entry'], x['stop'], risk, TPS, 4 * 24 * 10)))
        ctrl15 = control(rows15, s15, hold=4 * 24 * 10)
        print('\n== odniesienie: wejścia swingowe (strefy H1/H4 z absorpcją, CHoCH M15, ścieżka M15, do 10 dób), ta sama miara ==')
        for tp in TPS: print(f' cel {tp}R wszystkie: ' + line(rows15, ctrl15, tp, 0.0018)); print(f'{"":14}z trendem H4: ' + line([x for x in rows15 if x['trend']], [c for c in ctrl15 if c['trend']], tp, 0.0018))
