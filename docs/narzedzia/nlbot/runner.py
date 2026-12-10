"""Bot papierowy: jeden egzemplarz = jedna konfiguracja = jeden katalog stanu. Wiele botów może działać równolegle
(osobne stany i blokady, wspólny limiter i cache zapytań w run_bots.py). Brak zleceń, brak kluczy."""
import os, json, time, csv, fcntl, datetime, contextlib
from . import engine as E
from .exchanges import get_exchange, MIN, HOUR, DAY

def ceil_to(x, m): return -(-int(x) // m) * m
def floor_to(x, m): return int(x) // m * m
def iso(ms): return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M')

def path_candles(ex, sym, t_open, t_from, now):
    """Zamknięte świece ścieżki ceny jak w teście: 5m do pierwszej pełnej godziny po 7 dniach, potem 1H."""
    t7 = ceil_to(t_open + 7 * DAY, HOUR); out = []
    if t_from < t7:
        out += [c for c in ex.candles(sym, '5m', t_from, min(now, t7)) if c[0] + 5 * MIN <= now]
    if now > t7:
        out += [c for c in ex.candles(sym, '1H', max(t_from, t7), now) if c[0] + HOUR <= now]
    return out

def btc_state(ex, now):
    out = {}
    for key, gran, span in (('btc_d1', '1D', 60 * DAY), ('btc_h4', '4H', 20 * DAY)):
        try:
            step = ex.gran_ms(gran)
            cs = [c for c in ex.candles('BTCUSDT', gran, now - span, now) if c[0] + step <= now]
            cl = [c[4] for c in cs]
            out[key] = ('up' if cl[-1] > E.ema(cl, 20) else 'down') if len(cl) >= 25 else None
        except Exception: out[key] = None
    return out

class Bot:
    def __init__(self, cfg, out_dir, ex=None):
        self.cfg = cfg; self.ex = ex or get_exchange(cfg.exchange)
        self.dir = os.path.join(out_dir, cfg.name); os.makedirs(self.dir, exist_ok=True)
        self.sp = os.path.join(self.dir, 'state.json')
    # ---- stan i logi ----
    def _load(self):
        if os.path.exists(self.sp): return json.load(open(self.sp))
        return dict(created_at=int(time.time() * 1000), equity=float(self.cfg.account_start), known={}, positions=[], last_run=None)
    def _save(self, st):
        tmp = self.sp + '.tmp'; json.dump(st, open(tmp, 'w'), indent=1); os.replace(tmp, self.sp)
    def log(self, typ, **kw):
        row = dict(ts=iso(int(time.time() * 1000)), bot=self.cfg.name, type=typ, **kw)
        with open(os.path.join(self.dir, 'events.jsonl'), 'a') as f: f.write(json.dumps(row, ensure_ascii=False) + '\n')
        print(f"[{self.cfg.name}] {typ} " + ' '.join(f'{k}={v}' for k, v in kw.items()))
    @contextlib.contextmanager
    def _lock(self):
        f = open(os.path.join(self.dir, 'lock'), 'w')
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); yield True
        except BlockingIOError: yield False
        finally: f.close()
    # ---- krok ----
    def step(self, now=None):
        now = int(now or time.time() * 1000)
        with self._lock() as got:
            if not got: self.log('zajęty', info='inny egzemplarz tego bota już działa'); return False
            st = self._load()
            try:
                self._discover(st, now); self._enter(st, now); self._manage(st, now); self._log_oi(st, now)
            except Exception as e:
                self.log('błąd', info=repr(e)[:300])
            st['last_run'] = now; self._save(st)
        return True
    def _discover(self, st, now):
        c = self.cfg
        for x in self.ex.contracts():
            s = x['symbol']
            if s in st['known'] or not x['active'] or x['t_open'] is None: continue
            if x['t_open'] < now - c.lookback_days * DAY or x['t_open'] > now: continue
            te = x['t_open'] + int(c.entry_offset_h * HOUR)
            if x['is_rwa']:
                st['known'][s] = dict(status='skipped', reason='RWA/akcje tokenizowane', t_open=x['t_open'], base=x['base'], te=te); continue
            st['known'][s] = dict(status='watch', t_open=x['t_open'], base=x['base'], te=te)
            self.log('nowy kontrakt', symbol=s, start=iso(x['t_open']), wejscie_planowane=iso(te))
    def _enter(self, st, now):
        c = self.cfg; spot = None
        for s, k in list(st['known'].items()):
            if k['status'] != 'watch' or now < k['te']: continue
            late = (now - k['te']) / MIN
            if late > c.skip_after_min:
                k.update(status='skipped', reason=f'za późno ({late:.0f} min po planowanym wejściu)'); self.log('pominięty', symbol=s, powod=k['reason']); continue
            if spot is None: spot = self.ex.spot_open_times()
            group = E.classify(k['t_open'], spot.get(k['base']), now)
            if not E.accepts(c, group):
                k.update(status='skipped', reason=group); self.log('pominięty', symbol=s, powod=group); continue
            used = sum(p['margin'] for p in st['positions'])
            margin = min(c.margin_pct * st['equity'], st['equity'] - used)
            if len(st['positions']) >= c.max_open or margin < 1.0:
                k.update(status='skipped', reason='brak miejsca/depozytu'); self.log('pominięty', symbol=s, powod=k['reason']); continue
            on_time = late <= c.max_entry_lag_min
            want = ceil_to(k['te'], 5 * MIN) if on_time else floor_to(now, 5 * MIN)
            if now < want: continue
            cs = [x for x in self.ex.candles(s, '5m', want, want + 15 * MIN) if want <= x[0] <= now]
            if not cs: continue
            entry = cs[0][1]
            meta = dict(group=group, **(btc_state(self.ex, now) if c.btc_state else {}))
            pos = E.new_position(c, s, k['t_open'], cs[0][0], entry, margin, late_min=round(late, 1), **meta)
            st['positions'].append(pos); k['status'] = 'open'
            self.log('wejście SHORT', symbol=s, cena=entry, depozyt=round(margin, 2), stop=round(pos['stop_px'], 8),
                     cel=(round(entry * (1 - c.tp2), 8) if c.tp2 else None), spoznienie_min=round(late, 1), grupa=group)
    def _manage(self, st, now):
        c = self.cfg; keep = []
        for pos in st['positions']:
            t_from = (pos['last_t'] + 1) if pos['last_t'] is not None else pos['entry_t']
            ev = E.advance(c, pos, path_candles(self.ex, pos['sym'], pos['t_open'], t_from, now))
            if not pos['closed']: ev += E.expire(c, pos, now - HOUR)
            for e in ev: self.log(e['type'], symbol=pos['sym'], czas=iso(e['t']), cena=e['price'])
            if pos['closed']: self._finish(st, pos)
            else: keep.append(pos)
        st['positions'] = keep
    def _finish(self, st, pos):
        c = self.cfg
        try: fund = E.funding_frac(pos, c, self.ex.funding_history(pos['sym'], pos['entry_t']))
        except Exception as e: fund = 0.0; self.log('funding niedostępny', symbol=pos['sym'], info=repr(e)[:120])
        ret = E.result_pct(pos, c, fund); usdt = pos['margin'] * ret / 100
        st['equity'] += usdt; st['known'][pos['sym']]['status'] = 'done'
        row = dict(bot=c.name, sym=pos['sym'], group=pos.get('group'), start=iso(pos['t_open']), wejscie=iso(pos['entry_t']),
                   cena_wejscia=pos['entry'], wyjscie=iso(pos['exit_t']) if pos['exit_t'] else '', rodzaj=pos['kind'], tp1=pos['tp1_done'],
                   spoznienie_min=pos['late_min'], depozyt=round(pos['margin'], 4), wynik_pct_depozytu=round(ret, 2),
                   w_tym_funding_pct=round(c.lev * fund * 100, 2), wynik_usdt=round(usdt, 4), btc_d1=pos.get('btc_d1'), btc_h4=pos.get('btc_h4'))
        p = os.path.join(self.dir, 'trades.csv'); new = not os.path.exists(p)
        with open(p, 'a', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(row)); 
            if new: w.writeheader()
            w.writerow(row)
        self.log('zamknięta', symbol=pos['sym'], rodzaj=pos['kind'], wynik_pct=round(ret, 2), wynik_usdt=round(usdt, 3), konto=round(st['equity'], 2))
    def _log_oi(self, st, now):
        if not self.cfg.log_oi: return
        syms = {p['sym'] for p in st['positions']} | {s for s, k in st['known'].items() if k['status'] == 'watch' and now <= k['te'] + 2 * DAY}
        if not syms: return
        p = os.path.join(self.dir, 'oi_log.csv'); new = not os.path.exists(p)
        with open(p, 'a') as f:
            if new: f.write('ts_ms,symbol,open_interest\n')
            for s in sorted(syms):
                try: f.write(f'{now},{s},{self.ex.open_interest(s)}\n')
                except Exception: pass
    def status(self):
        st = self._load(); c = self.cfg
        print(f"[{c.name}] konto {st['equity']:.2f} USDT (start {c.account_start}), otwarte {len(st['positions'])}/{c.max_open}, "
              f"obserwowane {sum(1 for k in st['known'].values() if k['status']=='watch')}, ostatni przebieg {iso(st['last_run']) if st['last_run'] else '-'}")
        for p in st['positions']:
            print(f"   {p['sym']:14s} wejście {p['entry']} stop {p['stop_px']:.6g} depozyt {p['margin']:.2f} {iso(p['entry_t'])}")
