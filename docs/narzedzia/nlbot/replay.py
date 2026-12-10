"""Odtworzenie bota na historii z plików CSV (data/perpnew/SYMBOL_5m.csv i _1h.csv, format t,o,h,l,c,v,q).
Ten sam silnik (engine.advance) co w trybie na żywo; służy do sprawdzenia, że bot daje wynik testu, i do porównania wariantów.
Funding nie jest wliczany (brak historii dla starych kontraktów)."""
import csv, os, json, glob, types
from . import engine as E
from .engine import DAY, HOUR, MIN

def read(path):
    rows = []
    with open(path) as f:
        for r in csv.DictReader(f):
            if float(r['q']) > 0: rows.append((int(r['t']), float(r['o']), float(r['h']), float(r['l']), float(r['c'])))
    rows.sort(); return rows

def load_series(data_dir, sym):
    a = read(os.path.join(data_dir, f'{sym}_5m.csv')); b = read(os.path.join(data_dir, f'{sym}_1h.csv'))
    if len(a) < 20 or len(b) < 50: return None
    t_open = a[0][0]; b7 = [x for x in b if x[0] >= t_open + 7 * DAY]
    if not b7: return None
    t7 = b7[0][0]
    return dict(sym=sym, t_open=t_open, path=[x for x in a if x[0] < t7] + b7)

def replay(cfg, contracts_json, spot_json, data_dir, rule=None):
    cont = {x['symbol']: x for x in json.load(open(contracts_json))}
    spot = {x['baseCoin']: int(x['openTime']) for x in json.load(open(spot_json))}
    rule = rule or cfg.spot_rule; out = []
    for f in sorted(glob.glob(os.path.join(data_dir, '*_5m.csv'))):
        sym = os.path.basename(f)[:-7]; d = load_series(data_dir, sym)
        if not d or sym not in cont: continue
        base = cont[sym]['baseCoin']; so = spot.get(base); te = d['t_open'] + int(cfg.entry_offset_h * HOUR)
        g_hind = E.classify_hindsight(d['t_open'], so); g_now = E.classify(d['t_open'], so, te)
        if rule == 'hindsight': ok = g_hind in ('start razem ze spotem', 'perp przed spotem')
        else: ok = E.accepts(types.SimpleNamespace(spot_rule=rule), g_now)
        if not ok: continue
        path = d['path']; i0 = next((i for i, c in enumerate(path) if c[0] >= te), None)
        if i0 is None or i0 >= len(path) - 2: continue
        pos = E.new_position(cfg, sym, d['t_open'], path[i0][0], path[i0][1], 1.0, group=g_now, group_hind=g_hind)
        E.advance(cfg, pos, path[i0:])
        open_end = False
        if not pos['closed']:
            E._close(pos, 'czas', pos['last_t'], pos['last_close'], []); open_end = path[-1][0] < pos['entry_t'] + int(cfg.hold_days * DAY) - 2 * HOUR
        out.append(dict(sym=sym, t_open=d['t_open'], group=g_now, group_hind=g_hind, kind=pos['kind'], tp1=pos['tp1_done'], open_end=open_end,
                        ret=E.result_pct(pos, cfg), hours=((pos['exit_t'] or pos['last_t']) - pos['entry_t']) / HOUR,
                        month=__import__('datetime').datetime.fromtimestamp(d['t_open'] / 1000, __import__('datetime').timezone.utc).strftime('%Y-%m')))
    return out
