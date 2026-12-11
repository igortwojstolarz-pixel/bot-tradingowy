"""Buduje panel.json dla strony podglądu (docs/swingbot/index.html) z katalogów botów. Tylko odczyt; nic nie wysyła.
  python3 swingbot/panel_data.py --out <katalog_danych> --configs swingbot/configs --dest <plik.json>"""
import os, sys, json, csv, argparse, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from swingbot.runner import load_config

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
    p = st.get('position')
    if p and not p['closed']:
        r = p['r_px']; dr = p['d'] * (price - p['entry']) / r if price else 0.0; now_r = p['realized_r'] + p['qty_left'] * dr
        b['position'] = dict(d=p['d'], entry_t=p['entry_t'], entry=p['entry'], stop=p['stop'], stop0=p['stop0'], tp1=p['tp1_px'], tp2=p['tp2_px'], tp1_done=p['tp1_done'], qty_left=p['qty_left'], lev=p['lev'],
                             margin=p['margin'], risk_usdt=p['risk_usdt'], grade=p['grade'], mfe_r=p['mfe_r'], mae_r=p['mae_r'], now_r=now_r, now_usdt=now_r * p['risk_usdt'], price=price)
    tr = _csv(os.path.join(d, 'trades.csv')); pm = _csv(os.path.join(d, 'postmortem.csv'))
    b['trades'] = [{k: _num(v) for k, v in r.items()} | dict(t_in=_ts(r['wejscie']), t_out=_ts(r['wyjscie'])) for r in tr[-100:]]
    pts = [[_ts(r['wyjscie']), float(r['konto'])] for r in tr if _ts(r['wyjscie'])]
    b['equity_curve'] = [[min([st['created_at']] + [t - 1 for t, _ in pts[:1]]), cfg['account_start']]] + pts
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

def build(out, cfg_dir, now=None):
    now = int(now or dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    sh = os.path.join(out, '_shared'); stp = os.path.join(sh, 'status.json'); mp = os.path.join(sh, 'm15.json')
    status = json.load(open(stp)) if os.path.exists(stp) else {}
    m15 = json.load(open(mp)) if os.path.exists(mp) else []
    price = m15[-1][4] if m15 else None
    cfgs = [load_config(os.path.join(cfg_dir, f)) for f in sorted(os.listdir(cfg_dir)) if f.endswith('.json')] if os.path.isdir(cfg_dir) else []
    return dict(generated_at=now, price=price, status=status, candles=[r[:5] for r in m15[-192:]], bots=[bot_panel(out, c, price, now) for c in cfgs])

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--configs', default='swingbot/configs'); ap.add_argument('--dest', required=True)
    a = ap.parse_args(); data = build(a.out, a.configs)
    json.dump(data, open(a.dest + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), default=float); os.replace(a.dest + '.tmp', a.dest)
    print(f"panel.json: {len(data['bots'])} botów, {os.path.getsize(a.dest)} B")
