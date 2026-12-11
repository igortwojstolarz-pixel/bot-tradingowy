"""Silnik: konfiguracja, klasyfikacja listingu, strumieniowa symulacja pozycji short (odpowiednik sim() z newperp_exit.py)
oraz konto papierowe. Nie robi żadnych zapytań sieciowych i nie zna kluczy API."""
import json, types, math

MIN = 60000; HOUR = 3600000; DAY = 86400000
DEFAULTS = dict(
    name=None, exchange='bitget', enabled=True, side='short',
    entry_offset_h=24,            # wejście po tylu godzinach od otwarcia kontraktu
    stop=0.10,                    # stop początkowy w % CENY od wejścia
    tp1=None, f1=0.5,             # częściowe zamknięcie: ruch ceny w dół (np. 0.10) i jaka część pozycji
    tp2=0.20,                     # cel w % CENY (0.20 przy dźwigni 5 = +100% depozytu); None = bez celu
    after='orig',                 # po TP1: 'orig' stop zostaje, 'be' stop na wejście, 'trail' trailing reszty
    trail=None, trail_start=False,  # trailing w % od dołka; trail_start = od początku pozycji
    hold_days=30, lev=5, fee=0.0006, slip=0.003,
    account_start=200.0, margin_pct=0.10, max_open=10,
    spot_rule='strict',           # strict | allow_no_spot_yet | hindsight (hindsight tylko w replay)
    max_entry_lag_min=10,         # po tylu minutach od planowanego wejścia wejście jest oznaczone jako spóźnione
    skip_after_min=180,           # po tylu minutach od planowanego wejścia nie wchodzimy w ogóle (przegapione = pomijamy)
    lookback_days=3, log_oi=True, btc_state=True)

def load_config(path):
    c = dict(DEFAULTS); c.update(json.load(open(path)))
    if not c['name']: raise ValueError('config bez pola "name"')
    if c['side'] != 'short': raise ValueError('na razie tylko side="short"')
    if c['after'] not in ('orig', 'be', 'trail'): raise ValueError('after: orig|be|trail')
    if c['spot_rule'] not in ('strict', 'allow_no_spot_yet', 'hindsight'): raise ValueError('spot_rule')
    return types.SimpleNamespace(**c)

def classify(t_open, spot_open, known_at):
    """Grupa listingu. spot_open liczy się tylko, jeśli spot istniał w chwili known_at (bez wiedzy z przyszłości)."""
    if spot_open is None or spot_open > known_at: return 'brak spot w chwili wejścia'
    ds = (t_open - spot_open) / DAY
    if abs(ds) <= 1: return 'start razem ze spotem'
    return 'perp przed spotem' if ds < -1 else 'stary spot'

def classify_hindsight(t_open, spot_open):
    if spot_open is None: return 'brak spot'
    ds = (t_open - spot_open) / DAY
    if abs(ds) <= 1: return 'start razem ze spotem'
    return 'perp przed spotem' if ds < -1 else 'stary spot'

def accepts(cfg, group):
    ok = {'start razem ze spotem', 'perp przed spotem'}
    if cfg.spot_rule == 'allow_no_spot_yet': ok = ok | {'brak spot w chwili wejścia'}
    return group in ok

def new_position(cfg, sym, t_open, entry_t, entry, margin, late_min=0.0, **meta):
    p = dict(sym=sym, t_open=t_open, entry_t=entry_t, entry=entry, margin=margin, late_min=late_min,
             stop_px=entry * (1 + cfg.stop), low=entry, rem=1.0, pnl=0.0, tp1_done=False, tp1_t=None,
             last_t=None, last_close=None, closed=False, kind=None, exit_t=None)
    p.update(meta); return p

def advance(cfg, pos, candles):
    """Przetwarza zamknięte świece (t,o,h,l,c) w kolejności; zmienia pos; zwraca listę zdarzeń.
    Reguły jak w teście: stop pierwszy przy remisie w świecy, luka za stopem = otwarcie, koniec po hold_days."""
    ev = []; hold = int(cfg.hold_days * DAY); e = pos['entry']
    tp1_px = e * (1 - cfg.tp1) if cfg.tp1 is not None else None
    tp2_px = e * (1 - cfg.tp2) if cfg.tp2 is not None else None
    for (t, o, h, l, c) in candles:
        if pos['closed']: break
        if t < pos['entry_t'] or (pos['last_t'] is not None and t <= pos['last_t']): continue
        if t >= pos['entry_t'] + hold:
            _close(pos, 'czas', pos['last_t'], pos['last_close'], ev); break
        if h >= pos['stop_px']:
            fill = max(o, pos['stop_px']); pos['pnl'] += pos['rem'] * (e - fill) / e
            pos['rem'] = 0.0; pos['closed'] = True; pos['kind'] = 'stop'; pos['exit_t'] = t
            ev.append(dict(type='stop', t=t, price=fill)); pos['last_t'] = t; pos['last_close'] = c; break
        if tp1_px is not None and not pos['tp1_done'] and l <= tp1_px:
            pos['pnl'] += cfg.f1 * (e - tp1_px) / e; pos['rem'] -= cfg.f1; pos['tp1_done'] = True; pos['tp1_t'] = t
            ev.append(dict(type='tp1', t=t, price=tp1_px))
        if tp2_px is not None and l <= tp2_px:
            pos['pnl'] += pos['rem'] * (e - tp2_px) / e; pos['rem'] = 0.0; pos['closed'] = True; pos['kind'] = 'cel'; pos['exit_t'] = t
            ev.append(dict(type='cel', t=t, price=tp2_px)); pos['last_t'] = t; pos['last_close'] = c; break
        if l < pos['low']: pos['low'] = l
        if cfg.trail is not None and (cfg.trail_start or (pos['tp1_done'] and cfg.after == 'trail')):
            pos['stop_px'] = min(pos['stop_px'], pos['low'] * (1 + cfg.trail))
        if pos['tp1_done'] and cfg.after == 'be': pos['stop_px'] = min(pos['stop_px'], e)
        pos['last_t'] = t; pos['last_close'] = c
    return ev

def expire(cfg, pos, now_closed_until):
    """Zamyka pozycję 'czas', gdy minęło hold_days, a nowe świece już ich nie dotyczą (po ostatniej przetworzonej)."""
    ev = []
    if not pos['closed'] and pos['last_close'] is not None and now_closed_until >= pos['entry_t'] + int(cfg.hold_days * DAY):
        _close(pos, 'czas', pos['last_t'], pos['last_close'], ev)
    return ev

def _close(pos, kind, t, close_px, ev):
    if pos['closed'] or close_px is None: return
    e = pos['entry']; pos['pnl'] += pos['rem'] * (e - close_px) / e
    pos['rem'] = 0.0; pos['closed'] = True; pos['kind'] = kind; pos['exit_t'] = t
    ev.append(dict(type=kind, t=t, price=close_px))

def funding_frac(pos, cfg, payouts):
    """Funding w ułamku wartości pozycji (short dostaje przy dodatniej stawce, płaci przy ujemnej).
    payouts: lista (t, rate). Część zamknięta w TP1 nie płaci dalej."""
    end = pos['exit_t'] if pos['exit_t'] is not None else math.inf; tot = 0.0
    for t, r in payouts:
        if pos['entry_t'] < t <= end:
            frac = (1.0 - cfg.f1) if (pos['tp1_t'] is not None and t > pos['tp1_t']) else 1.0
            tot += r * frac
    return tot

def result_pct(pos, cfg, fund=0.0):
    """Wynik w % depozytu: dźwignia * (zysk z ceny - koszty + funding). Koszty jak w teście (2*(prowizja+poślizg))."""
    return cfg.lev * (pos['pnl'] - 2 * (cfg.fee + cfg.slip) + fund) * 100

def unrealized_pct(pos, cfg, price):
    return cfg.lev * (pos['pnl'] + pos['rem'] * (pos['entry'] - price) / pos['entry'] - 2 * (cfg.fee + cfg.slip)) * 100

def ema(vals, n):
    k = 2 / (n + 1); e = vals[0]
    for v in vals[1:]: e = v * k + e * (1 - k)
    return e
