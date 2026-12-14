"""Buduje panel.json dla strony podglądu (docs/swingbot/index.html) z katalogów botów. Tylko odczyt; nic nie wysyła.
  python3 swingbot/panel_data.py --out <katalog_danych> --configs swingbot/configs --dest <plik.json>"""
import os, sys, json, csv, argparse, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from swingbot.runner import load_config
from swingbot import odbicia as ODB

def _ts(s):
    try: return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
    except Exception: return None
def _jl(path, n):
    if not os.path.exists(path): return []
    rows = []
    for line in open(path, encoding='utf-8').read().splitlines()[-n:]:
        try: rows.append(json.loads(line))
        except Exception: pass
    return rows
def _csv(path):
    return list(csv.DictReader(open(path, encoding='utf-8'))) if os.path.exists(path) else []
def _num(x):
    try: return float(x)
    except Exception: return x

def bot_panel(out, cfg, price, now):
    d = os.path.join(out, cfg['name']); sp = os.path.join(d, 'state.json')
    st = json.load(open(sp)) if os.path.exists(sp) else None
    b = dict(name=cfg['name'], opis=cfg.get('opis', ''), tp1_r=cfg.get('tp1_r'), tp2_r=cfg['tp2_r'], after=cfg['after'], account_start=cfg['account_start'], enabled=cfg['enabled'], has_state=st is not None)
    if st is None: return b
    b.update(equity=st['equity'], n_trades=st['n_trades'], last_run=st['last_run'], paused_until=st['paused_until'], initialized=bool(st.get('initialized')))
    if cfg.get('tryb') == 'odbicia':
        rows = ODB.load(os.path.join(d, 'odbicia.csv'))
        acc = ODB.account(cfg, rows); since = st.get('odbicia_od') or now
        b.update(equity=acc['equity'], n_trades=acc['n'], equity_curve=[[since, cfg['account_start']]] + acc['curve'])
        last = [dict(r, usdt=round(acc['usdt'][r['id']], 2) if r['id'] in acc['usdt'] else None) for r in rows[-20:][::-1]]
        b['odbicia'] = dict(od=st.get('odbicia_od'), cele=cfg['cele_r'], grupy=ODB.summary(rows), otwarte=sum(1 for r in rows if not r['wynik']), ostatnie=last,
                            ryzyko_pct=cfg['ryzyko_pct'], na_koncie_otwarte=acc['open'], depozyt=acc['margin'], bez_pokrycia=acc['skipped'])
    p = st.get('position')
    if p and not p['closed']:
        r = p['r_px']; dr = p['d'] * (price - p['entry']) / r if price else 0.0; now_r = p['realized_r'] + p['qty_left'] * dr
        b['position'] = dict(d=p['d'], entry_t=p['entry_t'], entry=p['entry'], stop=p['stop'], stop0=p['stop0'], tp1=p['tp1_px'], tp2=p['tp2_px'], tp1_done=p['tp1_done'], qty_left=p['qty_left'], lev=p['lev'],
                             margin=p['margin'], risk_usdt=p['risk_usdt'], grade=p['grade'], mfe_r=p['mfe_r'], mae_r=p['mae_r'], now_r=now_r, now_usdt=now_r * p['risk_usdt'], price=price)
    tr = _csv(os.path.join(d, 'trades.csv')); pm = _csv(os.path.join(d, 'postmortem.csv'))
    b['trades'] = [{k: _num(v) for k, v in r.items()} | dict(t_in=_ts(r['wejscie']), t_out=_ts(r['wyjscie'])) for r in tr[-100:]]
    pts = [[_ts(r['wyjscie']), float(r['konto'])] for r in tr if _ts(r['wyjscie'])]
    if 'odbicia' not in b: b['equity_curve'] = [[min([st['created_at']] + [t - 1 for t, _ in pts[:1]]), cfg['account_start']]] + pts
    causes = {}
    for r in pm:
        c = causes.setdefault(r['cause'], [0, 0.0]); c[0] += 1; c[1] += float(r['net_r'])
    b['causes'] = {k: dict(n=v[0], avg_r=round(v[1] / v[0], 2)) for k, v in causes.items()}
    ev = _jl(os.path.join(d, 'events.jsonl'), 80); b['events'] = [dict(ts=e['ts'], type=e['type'], info=' '.join(f'{k}={v}' for k, v in e.items() if k not in ('ts', 'bot', 'type'))[:260]) for e in ev][-40:]
    b['advice'] = _jl(os.path.join(d, 'advice.jsonl'), 16)
    la = os.path.join(d, 'lessons_auto.md'); b['lessons_auto'] = open(la, encoding='utf-8').read()[:3500] if os.path.exists(la) else ''
    lm = os.path.join(d, 'lessons.md'); b['lessons'] = open(lm, encoding='utf-8').read()[:3500] if os.path.exists(lm) else ''
    b['errors_1h'] = sum(1 for e in ev if e['type'] == 'błąd' and _ts(e['ts']) and now - _ts(e['ts']) < 3600000)
    return b

def active_zones(out, price, now, thr=700.0, group=5, life_days=60, tfset=('h1', 'h4'), max_n=10, band=0.12):
    """Strefy swingu, które bot dziś uważa za ważne (tak jak engine.triggers: G wygasa po zamknięciu M15 poniżej dołu, R po zamknięciu powyżej góry, albo po 60 dniach).
    Zwraca najbliższe cenie, w pasie +-12%: [typ, dół, góra, interwał, czas powstania (ms), absorpcja BTC]."""
    from swingbot import engine as E
    sh = os.path.join(out, '_shared')
    try:
        h1 = json.load(open(os.path.join(sh, 'h1.json'))); m15 = json.load(open(os.path.join(sh, 'm15.json'))); ab = json.load(open(os.path.join(sh, 'absorb.json')))
    except Exception: return []
    s1 = E.arrays(h1); s4 = E.resample(s1, 4); m = E.arrays(m15)
    def absorb(t0, k, low, up):
        r = ab.get(f'{k}:{t0}'); return tuple(r) if r else None
    ev = E.build_marks(s1, 1, absorb, thr, group) + E.build_marks(s4, 4, absorb, thr, group)
    T, C = m['t'], m['c']; t_start = int(T[0]); res = []
    for e in ev:
        if e[0] < t_start or e[4] not in tfset: continue
        j0 = int((T >= e[0]).argmax()) if (T >= e[0]).any() else None
        if j0 is None or now - e[0] > life_days * 86400000: continue
        after = C[j0:]
        if (e[1] == 'G' and (after < e[2]).any()) or (e[1] == 'R' and (after > e[3]).any()): continue
        mid = (e[2] + e[3]) / 2
        if price and abs(mid - price) / price > band: continue
        res.append([e[1], float(e[2]), float(e[3]), e[4], int(e[0]), round(float(e[5].get('ab', 0)))])
    res.sort(key=lambda z: abs((z[1] + z[2]) / 2 - price) if price else 0)
    return res[:max_n]

def build(out, cfg_dir, now=None):
    now = int(now or dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    sh = os.path.join(out, '_shared'); stp = os.path.join(sh, 'status.json'); mp = os.path.join(sh, 'm15.json')
    status = json.load(open(stp)) if os.path.exists(stp) else {}
    m15 = json.load(open(mp)) if os.path.exists(mp) else []
    price = m15[-1][4] if m15 else None
    cfgs = [load_config(os.path.join(cfg_dir, f)) for f in sorted(os.listdir(cfg_dir)) if f.endswith('.json')] if os.path.isdir(cfg_dir) else []
    try: zones = active_zones(out, price, now)
    except Exception as e: zones = []; status = dict(status, zones_error=repr(e)[:120])
    return dict(generated_at=now, price=price, status=status, zones=zones, candles=[r[:5] for r in m15[-192:]], bots=[bot_panel(out, c, price, now) for c in cfgs])

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--configs', default='swingbot/configs'); ap.add_argument('--dest', required=True)
    a = ap.parse_args(); data = build(a.out, a.configs)
    json.dump(data, open(a.dest + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), default=float); os.replace(a.dest + '.tmp', a.dest)
    print(f"panel.json: {len(data['bots'])} botów, {os.path.getsize(a.dest)} B")
