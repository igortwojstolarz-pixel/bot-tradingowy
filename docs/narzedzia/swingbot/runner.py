"""Swingbot: papierowy bot BTC. Wejście: strefa swingu (zasady użytkownika) + CHoCH M15 + potwierdzenie + trend H4. Prowadzenie wg konfiguracji, dziennik, post mortem, polecenia nadzorcy.
Tylko papier: brak zleceń, brak kluczy API, wyłącznie publiczne dane Bitget. Wiele botów w jednym procesie dzieli dane (Hub); każdy ma własny stan i blokadę."""
import os, json, time, csv, fcntl, datetime, contextlib, threading
import numpy as np
from . import engine as E, postmortem as PM, touch as TOUCH, odbicia as ODB
from .data import Feed, HftFiles, STEP, HOUR, MIN

DAY = 24 * HOUR
DEFAULTS = dict(exchange='bitget', enabled=True, account_start=1000.0, thr=700.0, group=5, tfset=['h1', 'h4'], zone_life_days=60, buf=0.001, stop_mode='low', rmin=0.003, rmax=0.05,
                entry='choch', epoch=1, od_ms=None, trend=True, tryb=None, cele_r=[1, 2, 3], ryzyko_pct=0.005, tp1_r=None, tp1_frac=0.5, tp2_r=4, after='orig', trail_buf=0.005, hold_hours=240, fee_rt=0.0018, risk_by_grade=dict(A=0.20, B=0.15, C=0.10), max_lev=100,
                max_entry_lag_min=10, manage_tf='m15', require_warm=True, advisors=['oi', 'orderflow'], abs_budget_s=600, use_hft=True, hft_min_age_h=6, dyn_flip=False)
def load_config(path):
    c = dict(DEFAULTS); c.update(json.load(open(path)))
    if not c.get('name'): raise SystemExit(f'Brak nazwy bota w {path}')
    return c
def iso(ms): return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M')

class Hub:
    """Wspólne dane dla botów jednego procesu: świece H1 i M15, pamięć absorpcji (plik), sygnały (liczone raz na krok dla tych samych parametrów wejścia)."""
    def __init__(self, ex, shared_dir, zone_life_days=60, use_hft=True, hft_min_age_h=6):
        self.hft_age = hft_min_age_h * HOUR; self.feed = Feed(ex); self.dir = shared_dir; os.makedirs(shared_dir, exist_ok=True); self.lock = threading.RLock(); self.zl = zone_life_days
        self.h1 = self._load('h1.json', []); self.m15 = self._load('m15.json', []); self.ab = self._load('absorb.json', {}); self.last_refresh = None; self.pending = None; self.sig_cache = {}
        self.hft = None
        if use_hft:
            try: self.hft = HftFiles()
            except Exception: self.hft = None
    def _load(self, name, default):
        p = os.path.join(self.dir, name)
        return json.load(open(p)) if os.path.exists(p) else default
    def _save(self, name, obj):
        p = os.path.join(self.dir, name); json.dump(obj, open(p + '.tmp', 'w')); os.replace(p + '.tmp', p)
    def _sync(self, gran, name, rows, days, now):
        step = STEP[gran]; t_to = int(now) // step * step; t_from = (rows[-1][0] - 3 * step) if rows else t_to - days * DAY
        new = self.feed.candles(gran, t_from, t_to); d = {r[0]: tuple(r) for r in rows}; d.update({r[0]: r for r in new})
        out = [list(d[t]) for t in sorted(d) if t >= t_to - days * DAY]; self._save(name, out); return out
    def m1_bars(self, t_after, now):
        """Zamknięte świece M1 po t_after (bez zapisu na dysk; kilka sztuk na krok), wspólne dla botów kroku."""
        t_from = int(t_after) + MIN; t_to = int(now) // MIN * MIN; key = (t_from, t_to)
        with self.lock:
            if getattr(self, '_m1_key', None) == key: return self._m1_val
            rows = self.feed.candles('1m', t_from, t_to) if t_to > t_from else []
            self._m1_key = key; self._m1_val = rows; return rows
    def arrays(self):
        s1 = E.arrays(self.h1); return s1, E.resample(s1, 4), E.arrays(self.m15)
    def refresh(self, now, budget_s=600):
        with self.lock:
            if self.last_refresh is not None and now - self.last_refresh < 20000 and self.pending is not None: return
            self.h1 = self._sync('1H', 'h1.json', self.h1, self.zl + 20, now); self.m15 = self._sync('15m', 'm15.json', self.m15, self.zl + 2, now)
            s1, s4, m = self.arrays(); t_start = int(m['t'][0]); todo = []
            for k, s in ((1, s1), (4, s4)):
                for (t0, kk, low, up) in E.candidates(s, k):
                    if t0 + k * HOUR < t_start or f'{k}:{t0}' in self.ab: continue
                    todo.append((t0, kk, low, up))
            # najpierw strefy, które można wziąć z plików historycznych (szybko), na końcu świeże (z API giełdy, ok. 70 s na godzinę); w każdej grupie od najnowszych
            todo.sort(key=lambda z: (self.hft is None or z[0] + z[1] * HOUR >= now - self.hft_age, -z[0])); t_wall = time.time(); done = 0
            for (t0, k, low, up) in todo:
                if time.time() - t_wall > budget_s: break
                res = None; src = 'rest'
                if self.hft is not None and t0 + k * HOUR < now - self.hft_age: res = self.hft.absorption(t0, k, low, up); src = 'hft'
                else:
                    try: res = self.feed.absorption(t0, k, low, up)
                    except Exception: continue
                if res is None and src == 'rest': continue          # brak transakcji z API: spróbujemy w następnym kroku
                self.ab[f'{k}:{t0}'] = list(res) if res is not None else None; done += 1
                if done % 5 == 0: self._save('absorb.json', self.ab)
            if done: self._save('absorb.json', self.ab)
            self.pending = len(todo) - done; self.last_refresh = now; self.sig_cache = {}
            self._save('status.json', dict(updated=now, pending=self.pending, zones_to_compute=len(todo), h1=len(self.h1), m15=len(self.m15), absorb=len(self.ab),
                                           last_h1=self.h1[-1][0] if self.h1 else None, last_m15=self.m15[-1][0] if self.m15 else None, source='hft+rest' if self.hft else 'rest'))
    def signals(self, cfg, now):
        key = (cfg['entry'], cfg.get('mode'), cfg['thr'], cfg['group'], tuple(cfg['tfset']), cfg['buf'], cfg['stop_mode'], cfg['rmin'], cfg['rmax'], int(self.m15[-1][0]) if self.m15 else 0)
        with self.lock:
            if key in self.sig_cache: return self.sig_cache[key]
            s1, s4, m = self.arrays(); t_start = int(m['t'][0])
            def absorb(t0, k, low, up):
                r = self.ab.get(f'{k}:{t0}'); return tuple(r) if r else None
            ev = [e for e in E.build_marks(s1, 1, absorb, cfg['thr'], cfg['group']) + E.build_marks(s4, 4, absorb, cfg['thr'], cfg['group']) if e[0] >= t_start]
            nxt = self.feed.forming_open('15m', now)
            if cfg['entry'] == 'touch': out = TOUCH.touch_triggers(m, ev, E.trend_fn_from_h1(s1), cfg['buf'], cfg['rmin'], cfg['rmax'], next_open=nxt, life=cfg['zone_life_days'] * 96, tfset=tuple(cfg['tfset']), every=(cfg.get('mode') == 'flip'))
            else: out = E.triggers(m, ev, E.trend_fn_from_h1(s1), cfg['buf'], cfg['stop_mode'], cfg['rmin'], cfg['rmax'], next_open=nxt, life=cfg['zone_life_days'] * 96, tfset=tuple(cfg['tfset']))
            self.sig_cache[key] = (out, len(ev)); return self.sig_cache[key]

class Bot:
    def __init__(self, cfg, out_dir, hub):
        self.cfg = cfg; self.hub = hub; self.dir = os.path.join(out_dir, cfg['name']); os.makedirs(self.dir, exist_ok=True); self.sp = os.path.join(self.dir, 'state.json')
    def _fresh(self):
        return dict(created_at=int(time.time() * 1000), epoch=int(self.cfg['epoch']), equity=float(self.cfg['account_start']), position=None, last_trig_t=0, paused_until=0, applied=[], n_trades=0, last_run=None, last_advice_t=0)
    def _load(self):
        if os.path.exists(self.sp): return self._epoch(json.load(open(self.sp)))
        return self._fresh()
    def _epoch(self, st):
        """nowa epoka konfiguracji (`epoch` w configu większe niż w stanie): konto wraca do account_start, a pliki wyników poprzedniej epoki dostają przyrostek _epokaN (nic się nie kasuje).
        Gdy pozycja z poprzedniej epoki jest jeszcze otwarta, bot prowadzi ją do końca i dopiero potem zaczyna od nowa."""
        old = int(st.get('epoch', 1))
        if old == int(self.cfg['epoch']): return st
        if st.get('position') and not st['position'].get('closed'):
            if not st.get('epoka_czeka'): st['epoka_czeka'] = True; self.log('reset_konta_czeka', info='pozycja z poprzedniej epoki jest otwarta: reset konta po jej zamknięciu')
            return st
        for f in ('trades.csv', 'postmortem.csv', 'odbicia.csv', 'advice.jsonl', 'lessons_auto.md'):
            p = os.path.join(self.dir, f)
            if os.path.exists(p): os.replace(p, os.path.join(self.dir, f.replace('.', f'_epoka{old}.', 1)))
        new = self._fresh()
        self.log('reset_konta', epoka=new['epoch'], poprzednia_epoka=old, poprzednie_konto=round(st['equity'], 2), poprzednio_transakcji=st['n_trades'], nowe_konto=new['equity'], info='pliki poprzedniej epoki zostały jako *_epoka%d.*' % old)
        return new
    def _save(self, st): json.dump(st, open(self.sp + '.tmp', 'w'), indent=1, default=float); os.replace(self.sp + '.tmp', self.sp)
    def log(self, typ, **kw):
        row = dict(ts=iso(int(time.time() * 1000)), bot=self.cfg['name'], type=typ, **kw)
        with open(os.path.join(self.dir, 'events.jsonl'), 'a') as f: f.write(json.dumps(row, ensure_ascii=False, default=float) + '\n')
        print(f"[{self.cfg['name']}] {typ} " + ' '.join(f'{k}={v}' for k, v in kw.items()))
    @contextlib.contextmanager
    def _lock(self):
        f = open(os.path.join(self.dir, 'lock'), 'w')
        try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); yield True
        except BlockingIOError: yield False
        finally: f.close()
    # ---------------------------------------------------------------- krok
    def step(self, now=None):
        now = int(now or time.time() * 1000)
        with self._lock() as got:
            if not got: self.log('zajęty', info='inny egzemplarz tego bota już działa'); return False
            st = self._load()
            try:
                self.hub.refresh(now, self.cfg['abs_budget_s'])
                self._manage(st, now); self._overrides(st, now); self._manage(st, now)
                self._dyn_flip(st, now)
                if self.cfg['tryb'] == 'odbicia': self._odbicia(st, now)
                else: self._enter(st, now)
                self._advise(st, now)
                self._postmortem_enrich(now)
            except Exception as e:
                import traceback; self.log('błąd', info=repr(e)[:300], gdzie=traceback.format_exc().splitlines()[-3][:200])
            st['last_run'] = now; self._save(st)
        return True
    def _ref(self, pos):
        """cena i czas odniesienia dla poleceń nadzorcy: ostatnia zamknięta świeca, którą prowadzimy pozycję (M1 albo M15)"""
        if pos.get('last_c') is not None and pos.get('tf_ms'): return pos['last_t'] + pos['tf_ms'], pos['last_c']
        last = self.hub.m15[-1]; return last[0] + E.MIN15, last[4]
    # ---------------------------------------------------------------- polecenia nadzorcy
    def _overrides(self, st, now):
        p = os.path.join(self.dir, 'overrides.json')
        if not os.path.exists(p): return
        try: acts = json.load(open(p)).get('actions', [])
        except Exception as e: self.log('overrides_błąd', info=repr(e)[:120]); return
        for a in acts:
            if a.get('id') in st['applied']: continue
            pos = st['position']; typ = a.get('type'); st['applied'].append(a.get('id'))
            if typ in ('close_now', 'set_stop') and a.get('ts') and (now - int(a['ts'])) > 30 * 60000:      # stare polecenie (np. po odtworzeniu stanu) nie może dotknąć nowej pozycji
                self.log('nadzorca_polecenie_pominiete', id=a.get('id'), rodzaj=typ, powod='polecenie starsze niż 30 minut'); continue
            if typ == 'pause': st['paused_until'] = int(a.get('until_ts', now + 3600000)); self.log('nadzorca_pauza', do=iso(st['paused_until']), powod=a.get('reason'))
            elif typ == 'veto_entry': st['paused_until'] = max(st['paused_until'], int(a.get('until_ts', now + 3600000))); self.log('nadzorca_weto_wejscia', do=iso(st['paused_until']), powod=a.get('reason'))
            elif typ == 'close_now' and pos and not pos['closed']:
                t_ref, px_ref = self._ref(pos); E._close(pos, t_ref, px_ref, 'nadzorca'); self.log('nadzorca_zamkniecie', cena=px_ref, powod=a.get('reason')); self._finish(st, pos)
            elif typ == 'set_stop' and pos and not pos['closed']:
                new = float(a['price']); d = pos['d']; last_c = self._ref(pos)[1]
                ok = (new > pos['stop'] and new < last_c) if d > 0 else (new < pos['stop'] and new > last_c)       # tylko w stronę zysku, nigdy szerzej
                if ok: self.log('nadzorca_stop', stary=pos['stop'], nowy=new, powod=a.get('reason')); pos['stop'] = new
                else: self.log('nadzorca_stop_odrzucony', zadany=new, obecny=pos['stop'], powod='stop można przesuwać tylko bliżej ceny i nigdy szerzej')
            else: self.log('nadzorca_polecenie_pominiete', id=a.get('id'), rodzaj=typ, powod='brak pozycji albo nieznany typ')
    # ---------------------------------------------------------------- prowadzenie pozycji
    def _manage(self, st, now):
        pos = st['position']
        if not pos or pos['closed']: return
        s1, s4, m = self.hub.arrays(); step = pos.setdefault('tf_ms', MIN if self.cfg.get('manage_tf') == '1m' else E.MIN15)     # długość świecy ustalona raz na pozycję
        if step == MIN:
            try: bars = [tuple(r) for r in self.hub.m1_bars(pos['last_t'], now)]
            except Exception as e:
                if st.get('m1_err') != repr(e)[:80]: self.log('m1_błąd', info=repr(e)[:150], powod='krok pominięty, świece M1 dociągnę w następnym')
                st['m1_err'] = repr(e)[:80]; return
            st['m1_err'] = None
        else: bars = [tuple(r) for r in self.hub.m15 if r[0] > pos['last_t']]
        for e in E.advance(self.cfg, pos, bars, s1, step): self.log(e['type'], czas=iso(e['t']), cena=round(e['price'], 2), **({'stary': round(e['stary'], 2)} if 'stary' in e else {}))
        if pos['closed']: self._finish(st, pos)
    def _finish(self, st, pos):
        c = self.cfg
        try:
            fh = self.hub.feed.ex.funding_history('BTCUSDT', pos['entry_t']); fund = sum(r for t, r in fh if pos['entry_t'] < t <= pos['exit_t'])
            if not fh and pos['exit_t'] - pos['entry_t'] > 8 * HOUR: self.log('funding_niedostępny', info='API Bitget oddaje historię funding tylko ok. 90 dni wstecz; przyjęto 0')
        except Exception as e: fund = 0.0; self.log('funding_niedostępny', info=repr(e)[:100])
        gross, net = E.result_r(c, pos, fund); usdt = pos['risk_usdt'] * net; st['equity'] += usdt; st['n_trades'] += 1
        row = PM.make_row(c, pos, gross, net, fund); row['equity_po'] = round(st['equity'], 2); PM.append(os.path.join(self.dir, 'postmortem.csv'), row)
        t = dict(wejscie=iso(pos['entry_t']), wyjscie=iso(pos['exit_t']), kierunek='long' if pos['d'] > 0 else 'short', cena_wejscia=round(pos['entry'], 2), stop0=round(pos['stop0'], 2), rodzaj=pos['kind'],
                 ocena=pos['grade'], dzwignia=pos['lev'], depozyt=round(pos['margin'], 2), ryzyko_usdt=round(pos['risk_usdt'], 2), wynik_R_brutto=round(gross, 3), wynik_R_netto=round(net, 3), wynik_usdt=round(usdt, 2),
                 mfe_R=round(pos['mfe_r'], 2), mae_R=round(pos['mae_r'], 2), przyczyna=row['cause'], konto=round(st['equity'], 2))
        p = os.path.join(self.dir, 'trades.csv'); new = not os.path.exists(p)
        with open(p, 'a', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(t)); 
            if new: w.writeheader()
            w.writerow(t)
        self.log('zamknięta', **t); st['position'] = None; st['last_exit_t'] = int(pos['exit_t'])
        st['flip'] = dict(d=-pos['d'], px=pos.get('flip_px', pos['tp2_px']), t=int(pos['exit_t'])) if (c.get('mode') == 'flip' and pos['kind'] in ('tp2', 'strefa')) else None       # góra-dół: dojście do celu albo do przeciwnej strefy = zaproszenie do pozycji w drugą stronę na tej samej strefie
        PM.report(os.path.join(self.dir, 'postmortem.csv'), os.path.join(self.dir, 'lessons_auto.md'))
    # ---------------------------------------------------------------- góra-dół z dynamicznym celem (dyn_flip)
    def _dyn_flip(self, st, now):
        """dyn_flip (decyzja użytkownika 31.12.2026, tylko bot e w trybie góra-dół): otwarta pozycja zamyka się i odwraca na KAŻDEJ przeciwnej strefie, także takiej, która powstała po wejściu
        (cel ustalony przy wejściu zostaje jako dalszy limit: gdy cena dojdzie do niego pierwsza, działa jak dotąd). Sygnałem jest dotknięcie przeciwnej strefy po wejściu (long: strefa podaży,
        short: strefa popytu), czyli ten sam sygnał, który bez pozycji otworzyłby pozycję w drugą stronę. Wyjście po cenie otwarcia świecy M15 następującej po dotknięciu (ta sama cena i chwila co
        wejście w drugą stronę; do 15 minut po dotknięciu), nie po krawędzi strefy. Odwrócenie przechodzi zwykłą drogą _enter (is_flip), więc stop za dalszym brzegiem strefy + bufor, cel w najbliższej
        przeciwnej strefie i filtry rmin/rmax/target_ok są takie same; gdy wejście w drugą stronę nie przejdzie filtrów, bot stoi z boku do nowego dotknięcia. Sygnał starszy niż max_entry_lag_min
        jest pomijany ('przegapione': nie gonimy), więc po wdrożeniu reguła działa od nowych dotknięć, a nie wstecz."""
        c = self.cfg; pos = st['position']
        if not (c.get('dyn_flip') and c.get('mode') == 'flip') or not pos or pos['closed']: return
        if int(st.get('epoch', 1)) != int(c['epoch']) or now < st['paused_until']: return          # pozycja ze starej epoki jedzie starymi zasadami; pauza nadzorcy wstrzymuje też to
        if c['require_warm'] and self.hub.pending: return
        if 'dyn_t' not in st:          # pierwszy przebieg po włączeniu reguły: stare dotknięcia (sprzed wdrożenia) są historią, nie sygnałami; liczą się tylko świeże (w granicy max_entry_lag_min)
            st['dyn_t'] = int(now - c['max_entry_lag_min'] * 60000 - 1); self.log('dyn_flip_start', info='reguła włączona: stare dotknięcia przeciwnych stref pomijam bez wpisów, liczą się nowe')
        trs, _ = self.hub.signals(c, now)
        cand = sorted([x for x in trs if x['d'] == -pos['d'] and x['t'] > pos['entry_t'] and x['t'] > st.get('dyn_t', 0)], key=lambda x: (x['t'], -x['share']))
        for x in cand:
            st['dyn_t'] = int(x['t']); lag = (now - x['t']) / 60000
            if lag > c['max_entry_lag_min']:
                self.log('pominięte_zamknięcie', t=iso(x['t']), kierunek=x['d'], spoznienie_min=round(lag, 1), powod='dotknięcie przeciwnej strefy zauważone zbyt późno: przegapione = pomijamy')
                continue
            edge = x['zbot'] if x['d'] < 0 else x['ztop']          # krawędź strefy (short na podaży: dolna; long na popycie: górna), po której rozpoznaje się odwrócenie
            pos['flip_px'] = float(edge); E._close(pos, int(x['t']), float(x['entry']), 'strefa')
            self.log('strefa', czas=iso(x['t']), cena=round(x['entry'], 2), tf=x['tf'], strefa_dol=round(x['zbot'], 2), strefa_gora=round(x['ztop'], 2), powod='dotknięcie przeciwnej strefy: zamknięcie i odwrócenie (dyn_flip)')
            self._finish(st, pos); return
    # ---------------------------------------------------------------- wejście
    def _enter(self, st, now):
        c = self.cfg
        if st['position'] and not st['position']['closed']: return
        if int(st.get('epoch', 1)) != int(c['epoch']): return          # epoka czeka na reset konta (stara pozycja właśnie się zamknęła): bez nowych wejść, żeby reset nie odkładał się w nieskończoność
        if now < st['paused_until']: return
        if c['require_warm'] and self.hub.pending: 
            if not st.get('warm_logged'): self.log('rozgrzewka', do_policzenia=self.hub.pending, info='wejścia wstrzymane do czasu policzenia absorpcji świec z okna stref'); st['warm_logged'] = True
            return
        st['warm_logged'] = False
        trs, nev = self.hub.signals(c, now)
        if not st.get('initialized'):          # pierwszy przebieg: dotychczasowe wyzwolenia to historia, nie sygnały
            st['last_trig_t'] = max([x['t'] for x in trs], default=0); st['initialized'] = True
            self.log('start', stref_w_oknie=nev, wyzwolen_historycznych=len(trs), ostatnie=iso(st['last_trig_t']) if st['last_trig_t'] else '-'); return
        new = sorted([x for x in trs if x['t'] > st['last_trig_t']], key=lambda x: (x['t'], -x['share']))
        if not new: return
        st['last_trig_t'] = max(x['t'] for x in new); seen = set()
        for x in new:
            lag = (now - x['t']) / 60000; key = (x['t'], x['d'])
            if c.get('mode') == 'flip':          # góra-dół: wchodzimy na PIERWSZYM dotknięciu strefy albo odwracamy pozycję na strefie, do której właśnie dotarł cel; po stopie czekamy na NOWE dotknięcie
                if x['t'] < st.get('last_exit_t', 0):
                    if key not in seen: self.log('pominięte_sprzed_wyjścia', t=iso(x['t']), kierunek=x['d'], powod='dotknięcie strefy było przed zamknięciem poprzedniej pozycji')
                    seen.add(key); continue
                if not E.is_flip(st.get('flip'), x) and x['nt'] > 1: seen.add(key); continue          # kolejne dotknięcia tej samej strefy (poza odwróceniem) nie są sygnałem
            if c['trend'] and not x['trend']:
                if key not in seen: self.log('pominięte_trend', t=iso(x['t']), kierunek=x['d'], powod='przeciw trendowi EMA50 H4')
                seen.add(key); continue
            if lag > c['max_entry_lag_min']:
                if key not in seen: self.log('przegapione', t=iso(x['t']), spoznienie_min=round(lag, 1), powod='przegapione = pomijamy')
                seen.add(key); continue
            if not E.target_ok(c, x):
                if key not in seen: self.log('pominięte_miejsce', t=iso(x['t']), kierunek=x['d'], room_r=round(x['room'], 1), powod=f"cel od strefy do strefy: brak przeciwnej strefy w zasięgu albo mniej niż {c.get('min_room_r', 2.0)}R")
                seen.add(key); continue
            try: funding = self.hub.feed.funding_rate()
            except Exception: funding = None
            pos = E.new_position(c, x, st['equity'], funding); st['position'] = pos; flipped = E.is_flip(st.get('flip'), x); st['flip'] = None
            self.log('wejście', kierunek='long' if x['d'] > 0 else 'short', cena=round(x['entry'], 2), stop=round(x['stop'], 2), ryzyko_pct=round(x['risk'] * 100, 2), tp1=pos['tp1_px'], tp2=round(pos['tp2_px'], 2),
                     dzwignia=pos['lev'], depozyt=round(pos['margin'], 2), ryzyko_usdt=round(pos['risk_usdt'], 2), ocena=pos['grade'], interwal=x['tf'], odwrócenie=bool(flipped), spoznienie_min=round(lag, 1), absorpcja=round(x['ab']), vrat=round(x['vrat'], 2), room=round(x['room'], 1))
            break
    # ---------------------------------------------------------------- tryb "odbicia": każde dotknięcie jako osobna transakcja (odbicia.py)
    def _odbicia(self, st, now):
        if self.cfg['require_warm'] and self.hub.pending: return
        if not self.hub.m15 or self.hub.m15[-1][0] == st.get('odbicia_bar'): return
        since = st.setdefault('odbicia_od', self.cfg.get('od_ms') or now)
        path = os.path.join(self.dir, 'odbicia.csv')
        with self.hub.lock: new, done = ODB.update(self.cfg, path, self.hub.h1, self.hub.m15, self.hub.ab, since, iso)
        acc = ODB.account(self.cfg, ODB.load(path))
        for r in new: self.log('dotknięcie', t=r['wejscie'], kierunek=r['kierunek'], nr=r['dotkniecie'], wejscie=r['cena_wejscia'], stop=r['stop'])
        for r in done: self.log('odbicie_wynik', t=r['wejscie'], kierunek=r['kierunek'], nr=r['dotkniecie'], cele=r['cele'], R_netto=r['R_netto'], **({'usdt': round(acc['usdt'][r['id']], 2), 'konto': acc['equity']} if r['id'] in acc['usdt'] else {}))
        st['odbicia_bar'] = self.hub.m15[-1][0]
    # ---------------------------------------------------------------- dane doradcze (nie zmieniają pozycji)
    def _advise(self, st, now):
        pos = st['position']
        if not pos or pos['closed'] or not self.cfg['advisors']: return
        last = self.hub.m15[-1] if self.hub.m15 else None
        if not last or last[0] <= st['last_advice_t']: return
        row = dict(ts=iso(now), bar=iso(last[0]), close=last[4], mfe_r=round(pos['mfe_r'], 2), mae_r=round(pos['mae_r'], 2), stop=pos['stop'])
        try:
            if 'orderflow' in self.cfg['advisors']:
                trs = self.hub.feed.trades(last[0], last[0] + E.MIN15); bid = sum(q for _, _, q, s in trs if s == 'sell'); ask = sum(q for _, _, q, s in trs if s == 'buy'); tot = bid + ask
                row.update(vol_btc=round(tot, 1), delta_pct=round(pos['d'] * (ask - bid) / tot * 100, 1) if tot else None)     # + = napływ zgodny z pozycją
            if 'oi' in self.cfg['advisors']: row['oi'] = self.hub.feed.open_interest(); row['funding'] = self.hub.feed.funding_rate()
        except Exception as e: row['błąd'] = repr(e)[:80]
        with open(os.path.join(self.dir, 'advice.jsonl'), 'a') as f: f.write(json.dumps(row, default=float) + '\n')
        st['last_advice_t'] = last[0]
    def _postmortem_enrich(self, now):
        m = self.hub.m15
        def bars_after(t): return [tuple(r) for r in m if r[0] >= t]
        # wejście i stop początkowy odczytujemy z trades.csv (ta sama kolejność wierszy co w postmortem.csv)
        tp = os.path.join(self.dir, 'trades.csv'); pp = os.path.join(self.dir, 'postmortem.csv')
        if not (os.path.exists(tp) and os.path.exists(pp)): return
        tr = list(csv.DictReader(open(tp))); idx = {int(r['exit_t']): i for i, r in enumerate(csv.DictReader(open(pp)))}
        def pos_of2(r):
            t = tr[idx[int(r['exit_t'])]]; return float(t['cena_wejscia']), float(t['stop0']), int(float(r['d']))
        PM.enrich_sweeps(pp, bars_after, pos_of2)
    def status(self):
        st = self._load(); c = self.cfg; p = st['position']
        print(f"[{c['name']}] konto {st['equity']:.2f} USDT (start {c['account_start']}), transakcji {st['n_trades']}, ostatni przebieg {iso(st['last_run']) if st['last_run'] else '-'}, pauza do {iso(st['paused_until']) if st['paused_until'] else '-'}")
        if p and not p['closed']: print(f"   pozycja {'long' if p['d'] > 0 else 'short'} od {iso(p['entry_t'])}: wejście {p['entry']:.2f} stop {p['stop']:.2f} (początkowy {p['stop0']:.2f}) cel {p['tp2_px']:.2f} dźwignia {p['lev']}x ocena {p['grade']} MFE {p['mfe_r']:.2f}R MAE {p['mae_r']:.2f}R")
