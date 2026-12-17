"""Odtworzenie historii silnikiem swingbota: te same wyzwolenia, różne sposoby prowadzenia pozycji (jedna pozycja naraz, filtr trendu H4).
Uruchamianie jak check_equivalence.py (dane badawcze): PYTHONPATH=<narzedzia> python3 replay.py <katalog_swingpoi> <fp_btc.pkl>"""
import sys, os, json, pickle, datetime as dt, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from swingbot import engine as E, touch as TOUCH
H = E.H
SPLIT = int(dt.datetime(2026, 7, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
BASE = dict(tp1_r=None, tp1_frac=0.5, tp2_r=4, after='orig', trail_buf=0.005, hold_hours=240, fee_rt=0.0018, risk_by_grade=dict(A=0.20, B=0.15, C=0.10))
VARIANTS = {
    'A  stały cel 2R': dict(tp2_r=2), 'A  stały cel 4R': dict(tp2_r=4), 'A  stały cel 7R': dict(tp2_r=7),
    'B  TP1 2R (50%) + cel 7R, stop zostaje': dict(tp1_r=2, tp2_r=7, after='orig'),
    'B2 TP1 2R (50%) + cel 7R, stop za swingiem H1': dict(tp1_r=2, tp2_r=7, after='trail_h1'),
    'B3 TP1 3R (50%) + cel 9R, stop za swingiem H1': dict(tp1_r=3, tp2_r=9, after='trail_h1'),
    'D  od strefy do strefy, min 2R': dict(target='zone', min_room_r=2.0),
    'D3 od strefy do strefy, min 3R': dict(target='zone', min_room_r=3.0),
    'D1 od strefy do strefy, min 1,5R': dict(target='zone', min_room_r=1.5),
    'D4 od strefy do strefy, min 2R, TP1 1R 50% + trailing': dict(target='zone', min_room_r=2.0, tp1_r=1, after='trail_h1'),
    'T3 wejście na dotknięciu, cel 3R (mechaniczny zapas dla nadzorcy)': dict(entry='touch', tp2_r=3),
    'T2 wejście na dotknięciu, cel 2R': dict(entry='touch', tp2_r=2),
    'T4 wejście na dotknięciu, cel 4R': dict(entry='touch', tp2_r=4),
    'T1 wejście na dotknięciu, TP1 1R 50% + trailing': dict(entry='touch', tp2_r=20, tp1_r=1, after='trail_h1'),
    'Z2 dotknięcie, bez filtra trendu, od strefy do strefy min 2R': dict(entry='touch', trend=False, target='zone', min_room_r=2.0),
    'Z15 dotknięcie, bez filtra trendu, od strefy do strefy min 1,5R': dict(entry='touch', trend=False, target='zone', min_room_r=1.5),
    'Z3 dotknięcie, bez filtra trendu, od strefy do strefy min 3R': dict(entry='touch', trend=False, target='zone', min_room_r=3.0),
    'ZT dotknięcie, bez filtra trendu, cel 3R': dict(entry='touch', trend=False, tp2_r=3),
    'Z4 dotknięcie, bez filtra trendu, cel 4R (konfiguracja e od 15.12)': dict(entry='touch', trend=False, tp2_r=4),
    'Z2R dotknięcie, bez filtra trendu, cel 2R': dict(entry='touch', trend=False, tp2_r=2),
    'Z2T dotknięcie, trend H4, od strefy do strefy min 2R': dict(entry='touch', target='zone', min_room_r=2.0),
    # hipoteza 17.12.2026 (zapisana przed testem): szerszy bufor stopu poprawia wynik netto w R wejść na dotknięciu; główny test: 0,5% przy celu 4R
    'B01 dotknięcie, bez trendu, cel 4R, bufor 0,1% (jak do 17.12)': dict(entry='touch', trend=False, tp2_r=4, buf=0.001),
    'B05 dotknięcie, bez trendu, cel 4R, bufor 0,5%': dict(entry='touch', trend=False, tp2_r=4, buf=0.005),
    'B10 dotknięcie, bez trendu, cel 4R, bufor 1,0%': dict(entry='touch', trend=False, tp2_r=4, buf=0.01),
    'B15 dotknięcie, bez trendu, cel 4R, bufor 1,5%': dict(entry='touch', trend=False, tp2_r=4, buf=0.015),
    # bot e od epoki 3 (góra-dół): cel = przeciwna strefa bez minimum, depozyt 25% konta, dźwignia 10x; po zamknięciu pierwsze dotknięcie przeciwnej strefy otwiera pozycję w drugą stronę
    'F01 góra-dół, bufor 0,1%, depozyt 25% x10': dict(entry='touch', trend=False, target='zone', min_room_r=0.0, buf=0.001, margin_frac=0.25, lev_fixed=10, mode='flip'),
    'F05 góra-dół, bufor 0,5%, depozyt 25% x10': dict(entry='touch', trend=False, target='zone', min_room_r=0.0, buf=0.005, margin_frac=0.25, lev_fixed=10, mode='flip'),
    'F10 góra-dół, bufor 1,0%, depozyt 25% x10 (konfiguracja e od epoki 3)': dict(entry='touch', trend=False, target='zone', min_room_r=0.0, buf=0.01, margin_frac=0.25, lev_fixed=10, mode='flip'),
    'F15 góra-dół, bufor 1,5%, depozyt 25% x10': dict(entry='touch', trend=False, target='zone', min_room_r=0.0, buf=0.015, margin_frac=0.25, lev_fixed=10, mode='flip'),
}
def simulate(cfg, trs, m15, s1, trend_only=True):
    T = m15['t']; bars_all = list(zip(T, m15['o'], m15['h'], m15['l'], m15['c'], m15['v'])); free = -1; out = []; flip = None; flipmode = cfg.get('mode') == 'flip'
    for x in sorted(trs, key=lambda x: x['j']):
        if x['j'] + 1 <= free or (trend_only and not x['trend']): continue
        if flipmode and x['nt'] > 1 and not E.is_flip(flip, x): continue          # góra-dół: pierwsze dotknięcie albo odwrócenie na strefie docelowej
        if not E.target_ok(cfg, x): continue
        was_flip = E.is_flip(flip, x); pos = E.new_position(cfg, x, 1000.0); flip = None
        j0 = x['j'] + 1; bars = bars_all[j0:]
        k = 0
        while not pos['closed'] and k < len(bars):
            chunk = bars[k:k + 96]; E.advance(cfg, pos, chunk, s1); k += 96
        if not pos['closed']: continue
        q = int(np.searchsorted(T, pos['exit_t'] - E.MIN15)); free = q
        if flipmode and pos['kind'] == 'tp2': flip = dict(d=-pos['d'], px=pos['tp2_px'], t=int(pos['exit_t']))
        hold_h = (pos['exit_t'] - pos['entry_t']) / H; fund = 0.0001 * hold_h / 8 if pos['d'] > 0 else 0.0
        g, n = E.result_r(cfg, pos, fund); out.append(dict(t=pos['entry_t'], gross=g, net=n, kind=pos['kind'], mfe=pos['mfe_r'], mae=pos['mae_r'], acc=n * pos['risk_usdt'] / 1000.0, d=pos['d'], exit_t=pos['exit_t'], flip=was_flip, room=x['room'], risk=x['risk']))
    return out
def line(tr):
    if not tr: return 'N0'
    n = np.array([x['net'] for x in tr]); g = np.array([x['gross'] for x in tr]); win = np.mean([x['gross'] > 0 for x in tr]) * 100
    se = n.std() / np.sqrt(len(n)) if len(n) > 1 else float('nan')
    cum = np.cumsum([x['acc'] for x in tr]) * 100; dd = float((np.maximum.accumulate(np.concatenate([[0], cum])) - np.concatenate([[0], cum])).max())
    return f"N {len(tr):3d} | trafione zysk {win:3.0f}% | brutto {g.mean():+.2f}R | netto {n.mean():+.2f}R (t {n.mean()/se if se else 0:+.1f}) | konto {cum[-1]:+.0f}% (maks. obsunięcie {dd:.0f} pp)"
if __name__ == '__main__':
    wd, fpp = sys.argv[1], sys.argv[2]; os.chdir(wd); sys.path.insert(0, wd)
    FP = pickle.load(open(fpp, 'rb')); BIN = 5.0
    def absorb(t0, k, low, up):
        bid = ask = tb = 0.0
        for j in range(k):
            f = FP.get(int(t0) + j * H)
            if not f or 'miss' in f: return None
            m = (f['bins'] * BIN + BIN / 2 >= low[0]) & (f['bins'] * BIN + BIN / 2 <= low[1]); bid += float(f['bid'][m].sum())
            m = (f['bins'] * BIN + BIN / 2 >= up[0]) & (f['bins'] * BIN + BIN / 2 <= up[1]); ask += float(f['ask'][m].sum()); tb += float(f['bid'].sum() + f['ask'].sum())
        return bid, ask, tb
    s1 = E.arrays(json.load(open('h1.json'))['BTCUSDT']); s4 = E.resample(s1, 4); m15 = E.arrays(json.load(open('m15.json')))
    ev = E.build_marks(s1, 1, absorb) + E.build_marks(s4, 4, absorb); trs = E.triggers(m15, ev, E.trend_fn_from_h1(s1), buf=0.001, stop_mode='low')
    print(f'wyzwoleń {len(trs)}; z trendem H4 {sum(1 for x in trs if x["trend"])}')
    trs_t = TOUCH.touch_triggers(m15, ev, E.trend_fn_from_h1(s1), buf=0.001, rmin=0.003, rmax=0.05)
    print(f'wyzwoleń na dotknięciu {len(trs_t)}; z trendem H4 {sum(1 for x in trs_t if x["trend"])}')
    by_buf = {(0.001, False): trs_t}
    def touch_for(b, every=False):
        if (b, every) not in by_buf: by_buf[(b, every)] = TOUCH.touch_triggers(m15, ev, E.trend_fn_from_h1(s1), buf=b, rmin=0.003, rmax=0.05, every=every)
        return by_buf[(b, every)]
    for nm, ch in VARIANTS.items():
        cfg = dict(BASE, **ch); tr = simulate(cfg, touch_for(ch.get('buf', 0.001), ch.get('mode') == 'flip') if ch.get('entry') == 'touch' else trs, m15, s1, trend_only=ch.get('trend', True))
        a = [x for x in tr if x['t'] < SPLIT]; b = [x for x in tr if x['t'] >= SPLIT]
        print(f'{nm:48}| {line(tr)}\n{"":48}|   I połowa: {line(a)}\n{"":48}|   II połowa: {line(b)}')
