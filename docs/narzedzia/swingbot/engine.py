"""Silnik swingbota (czysta logika, bez sieci): strefy swingu wg zasad użytkownika (RV >= 2, absorpcja >= 700 BTC w strefie knota, grupowanie 5 świec),
wejście po CHoCH na M15 z potwierdzeniem, filtr trendu EMA50 H4, pozycja papierowa i jej prowadzenie. Ta sama logika służy botowi na żywo i odtworzeniu historii."""
import numpy as np

H = 3600000
MIN15 = 900000
MIN5 = 300000

# ------------------------------------------------------------------ świece
def arrays(rows):
    a = np.array(rows, float)
    return dict(t=a[:, 0].astype(np.int64), o=a[:, 1], h=a[:, 2], l=a[:, 3], c=a[:, 4], v=a[:, 5])

def resample(s, k):
    key = s['t'] // (k * H); out = {x: [] for x in 'tohlcv'}
    for kk in np.unique(key):
        m = np.where(key == kk)[0]
        if len(m) != k: continue
        out['t'].append(kk * k * H); out['o'].append(s['o'][m[0]]); out['h'].append(s['h'][m].max()); out['l'].append(s['l'][m].min())
        out['c'].append(s['c'][m[-1]]); out['v'].append(s['v'][m].sum())
    return {x: np.array(v) for x, v in out.items()}

def rv(s, n=20):
    v = s['v']; out = np.full(len(v), np.nan); cs = np.concatenate([[0], np.cumsum(v)])
    for i in range(n, len(v)):
        m = (cs[i] - cs[i - n]) / n
        out[i] = v[i] / m if m > 0 else np.nan
    return out

def wick_zones(s, i):
    """(strefa dolna, strefa górna, zakres): knot > 10% zakresu, inaczej 25% zakresu"""
    o, h, l, c = s['o'][i], s['h'][i], s['l'][i], s['c'][i]; r = h - l
    if r <= 0: return None
    lw, uw = min(o, c) - l, h - max(o, c)
    low = (l, min(o, c)) if lw > 0.10 * r else (l, l + 0.25 * r)
    up = (max(o, c), h) if uw > 0.10 * r else (h - 0.25 * r, h)
    return low, up, r

# ------------------------------------------------------------------ strefy swingu
def build_marks(s, k, absorb, thr=700.0, group=5, i_from=20):
    """Znaczniki swingu na świecach k-godzinnych. absorb(t0, k, low, up) -> (bid_w_dolnej, ask_w_górnej, wolumen_łączny) albo None (brak danych).
    Zwraca zdarzenia (czas dostępności = zamknięcie świecy, typ 'G' dla swing low / 'R' dla swing high, dół strefy, góra strefy, indeks, info)."""
    rvv = rv(s); ev = []; last = {'G': -99, 'R': -99}; lz = {}
    for i in range(max(20, i_from), len(s['t'])):
        if not (rvv[i] >= 2): continue
        z = wick_zones(s, i)
        if not z: continue
        low, up, r = z
        res = absorb(int(s['t'][i]), k, low, up)
        if res is None: continue
        bl, au, tot = res; ql, qu = bl >= thr, au >= thr
        if ql and qu:
            if abs(bl - au) < 1e-9: continue
            side = 'low' if bl > au else 'high'
        elif ql: side = 'low'
        elif qu: side = 'high'
        else: continue
        typ, (zb, zt), ab = ('G', low, bl) if side == 'low' else ('R', up, au)
        if i - last[typ] <= group and typ in lz: zb, zt = min(zb, lz[typ][0]), max(zt, lz[typ][1])
        last[typ] = i; lz[typ] = (zb, zt)
        ev.append((int(s['t'][i]) + k * H, typ, zb, zt, 'h4' if k == 4 else 'h1', dict(ab=ab, share=ab / tot if tot else 0.0, rv=float(rvv[i]), k=k, other=(au if side == 'low' else bl))))
    return ev

def candidates(s, k, i_from=20):
    """Świece, dla których trzeba policzyć absorpcję (RV >= 2 i zakres > 0): [(t0, k, low, up)]"""
    rvv = rv(s); out = []
    for i in range(max(20, i_from), len(s['t'])):
        if rvv[i] >= 2:
            z = wick_zones(s, i)
            if z: out.append((int(s['t'][i]), k, z[0], z[1]))
    return out

def trend_fn_from_h1(s1):
    """EMA50 na H4 (zamknięcia świec H4 złożonych z H1); zwraca f(t_ms) -> True (trend wzrostowy) / False / None"""
    s4 = resample(s1, 4); t4, c4 = s4['t'], s4['c']; ema = np.zeros(len(c4)); a = 2 / 51
    for k in range(len(c4)): ema[k] = c4[k] if k == 0 else ema[k - 1] + a * (c4[k] - ema[k - 1])
    t4end = t4 + 4 * H
    def f(t):
        k = int(np.searchsorted(t4end, t, side='right')) - 1
        return bool(c4[k] > ema[k]) if k >= 0 else None
    return f

# ------------------------------------------------------------------ wyzwolenia CHoCH M15
def triggers(m, ev, trend, buf=0.001, stop_mode='low', rmin=0.003, rmax=0.05, j_from=60, next_open=None, life=5760, window=8, lookback=16, tfset=('h1', 'h4'), step=MIN15):
    """Odtwarza strefy i dotknięcia od początku podanych świec M15 i zwraca WSZYSTKIE wyzwolenia (bez ograniczenia jednej pozycji):
    zamknięcie M15 poza ostatnim zatwierdzonym fraktalem M15 (w = 2, z ostatnich 16 świec) w ciągu 8 świec od dotknięcia strefy + potwierdzenie
    (wolumen >= 2x MA20 albo świeca impulsowa). Wejście na otwarciu następnej świecy (dla ostatniej świecy: next_open). Stop: skrajność od dotknięcia ('low') albo dalszy brzeg strefy ('zone')."""
    T, O, Hh, L, C, V = m['t'], m['o'], m['h'], m['l'], m['c'], m['v']; n = len(T)
    shi = np.zeros(n, bool); slo = np.zeros(n, bool)
    for k in range(2, n - 2):
        shi[k] = Hh[k] > max(Hh[k - 2], Hh[k - 1], Hh[k + 1], Hh[k + 2]); slo[k] = L[k] < min(L[k - 2], L[k - 1], L[k + 1], L[k + 2])
    cs = np.concatenate([[0], np.cumsum(V)]); vma = np.full(n, np.nan)
    for j in range(20, n): vma[j] = (cs[j] - cs[j - 20]) / 20
    trr = np.maximum(Hh - L, np.maximum(abs(Hh - np.roll(C, 1)), abs(L - np.roll(C, 1)))); atr = np.full(n, np.nan)
    for j in range(15, n): atr[j] = trr[j - 14:j].mean()
    evs = sorted([e for e in ev if e[4] in tfset], key=lambda x: (x[0], x[1], x[2], x[3], x[4])); act = []; p = 0; out = []
    for j in range(j_from, n):
        while p < len(evs) and evs[p][0] <= T[j]:
            e = evs[p]; p += 1
            act.append(dict(typ=e[1], bot=e[2], top=e[3], tf=e[4], info=e[5], born=j, touch=-999, start=-999, ext=0.0, trig=True, nt=0))
        keep = []
        for z in act:
            if j - z['born'] > life: continue
            d = 1 if z['typ'] == 'G' else -1
            if d > 0:
                if C[j] < z['bot']: continue
                touch = L[j] <= z['top']
            else:
                if C[j] > z['top']: continue
                touch = Hh[j] >= z['bot']
            keep.append(z)
            if touch:
                if j - z['touch'] > window: z['start'] = j; z['ext'] = L[j] if d > 0 else Hh[j]; z['trig'] = False; z['nt'] += 1
                z['touch'] = j
            if z['touch'] >= 0 and j - z['touch'] <= window and not z['trig']:
                z['ext'] = min(z['ext'], L[j]) if d > 0 else max(z['ext'], Hh[j])
                ks = [q for q in range(j - lookback, j - 1) if (shi[q] if d > 0 else slo[q])]
                if not ks: continue
                lv = Hh[ks[-1]] if d > 0 else L[ks[-1]]
                if not ((C[j] > lv and C[j - 1] <= lv) if d > 0 else (C[j] < lv and C[j - 1] >= lv)): continue
                rng = Hh[j] - L[j]; body = (C[j] - O[j]) * d
                spike = V[j] >= 2 * vma[j]; imp = body >= 0.6 * rng and rng >= 1.2 * atr[j] and body > 0
                if not (spike or imp): continue
                z['trig'] = True
                if j + 1 < n: ent = O[j + 1]; t_ent = int(T[j + 1])
                elif next_open is not None: ent = float(next_open); t_ent = int(T[j] + step)
                else: continue
                base = z['ext'] if stop_mode == 'low' else (min(z['ext'], z['bot']) if d > 0 else max(z['ext'], z['top']))
                stop = base * (1 - buf) if d > 0 else base * (1 + buf); risk = (ent - stop) * d
                if risk <= 0 or risk / ent < rmin or risk / ent > rmax: continue
                opp = [((w['bot'] - ent) if d > 0 else (ent - w['top'])) / risk for w in act if w['typ'] == ('R' if d > 0 else 'G') and (((w['bot'] - ent) if d > 0 else (ent - w['top'])) > 0)]
                zi = z['info']; tr_up = trend(t_ent)
                out.append(dict(j=j, t=t_ent, d=d, tf=z['tf'], trend=int(tr_up == (d > 0)) if tr_up is not None else None, entry=float(ent), stop=float(stop), risk=risk / ent,
                                width=(z['top'] - z['bot']) / ent, ab=zi['ab'], share=zi['share'], srcrv=zi['rv'], age_h=(j - z['born']) * step / H, nt=z['nt'],
                                pen=((z['top'] - z['ext']) if d > 0 else (z['ext'] - z['bot'])) / max(z['top'] - z['bot'], 1e-9), wait=j - z['start'], vrat=float(V[j] / vma[j]),
                                body=body / max(rng, 1e-9), rngatr=float(rng / atr[j]), spike=int(spike), imp=int(imp), lvdist=((C[j] - lv) * d) / risk,
                                room=min(10.0, min(opp)) if opp else 10.0, hour=int((t_ent // H) % 24), dow=int((t_ent // 86400000 + 3) % 7), zbot=z['bot'], ztop=z['top']))
        act = keep
    return out

# ------------------------------------------------------------------ pozycja papierowa
def grade(trig, funding=None):
    """Ocena A/B/C wg procedury (atuty +1): skok wolumenu >= 2x MA20 na świecy wyzwalającej; POI przy okrągłej liczbie (tysiąc +- 0,3%);
    funding po naszej stronie; R:R do celu >= 1:3 (liczone przy otwarciu). Sweep płynności i spadek OI nie są liczone (brak danych w v1)."""
    pts = int(trig['spike'])
    px = trig['entry']; rn = round(px / 1000) * 1000
    pts += int(abs(px - rn) / px <= 0.003)
    if funding is not None: pts += int((trig['d'] > 0 and funding <= 0) or (trig['d'] < 0 and funding >= 0))
    return pts

def target_mult(cfg, trig):
    """cel w R: stały (tp2_r) albo 'od strefy do strefy' (target='zone': krawędź najbliższej przeciwnej strefy z chwili wejścia; room = odległość w R, 10 = brak strefy w zasięgu 10R)"""
    if cfg.get('target') == 'zone': return float(trig['room'])
    return float(cfg['tp2_r'])

def target_ok(cfg, trig):
    """czy wejście ma sens przy tym celu: dla 'zone' wymagana strefa docelowa w zasięgu i co najmniej min_room_r (R:R z procedury min. 1:2)"""
    if cfg.get('target') != 'zone': return True
    return trig.get('room') is not None and cfg.get('min_room_r', 2.0) <= trig['room'] < 10.0

def is_flip(flip, trig):
    """tryb góra-dół: czy sygnał jest odwróceniem na strefie, do której dotarł cel poprzedniej pozycji (ta sama krawędź strefy, przeciwny kierunek, ta sama świeca M15)"""
    if not flip or trig['d'] != flip['d']: return False
    edge = trig['zbot'] if trig['d'] < 0 else trig['ztop']          # short na strefie podaży: cel longa to jej dolna krawędź; long na strefie popytu: cel shorta to jej górna krawędź
    return abs(edge - flip['px']) <= 0.01 and 0 <= trig['t'] - flip['t'] <= MIN15

def new_position(cfg, trig, equity, funding=None):
    d = trig['d']; stop_frac = trig['risk']; tmult = target_mult(cfg, trig); g = grade(trig, funding) + int(tmult >= 3)
    letter = 'A' if g >= 4 else ('B' if g >= 2 else 'C')
    if cfg.get('margin_frac'):
        # stały depozyt (część konta) przy stałej, małej dźwigni: pozycja = depozyt × dźwignia, ryzyko w USDT wynika z odległości stopu (ocena A/B/C tylko opisowo)
        lev = int(cfg.get('lev_fixed', 10)); margin = equity * float(cfg['margin_frac']); notional = margin * lev; risk_usdt = notional * stop_frac
    else:
        risk_pct = cfg['risk_by_grade'][letter]
        risk_usdt = equity * risk_pct; notional = risk_usdt / stop_frac
        lev = max(1, int(45 / (stop_frac * 100) // 10 * 10)) if 45 / (stop_frac * 100) >= 10 else max(1, int(45 / (stop_frac * 100)))
        lev = min(lev, cfg.get('max_lev', 100)); margin = notional / lev
        if margin > equity: margin = equity; notional = margin * lev; risk_usdt = notional * stop_frac
    ent, stop = trig['entry'], trig['stop']; r = abs(ent - stop)
    pos = dict(d=d, entry=ent, stop=stop, stop0=stop, r_px=r, entry_t=trig['t'], notional=notional, margin=margin, lev=lev, risk_usdt=risk_usdt, grade=letter, grade_pts=g,
               qty_left=1.0, tp1_done=False, closed=False, exit_t=None, exit_px=None, kind=None, last_t=trig['t'] - MIN15, realized_r=0.0,
               mae_r=0.0, mfe_r=0.0, t_mfe=trig['t'], trig=trig)
    pos['tp1_px'] = ent + d * cfg['tp1_r'] * r if cfg.get('tp1_r') else None
    pos['tp2_px'] = ent + d * tmult * r
    return pos

def h1_swings_confirmed(s1, t_now):
    """ostatni potwierdzony fraktal H1 (w = 2) do chwili t_now: (swing_low, swing_high) albo None"""
    n = int((s1['t'] + H <= t_now).sum()); lo = hi = None
    for k in range(n - 3, 1, -1):
        if lo is None and s1['l'][k] < min(s1['l'][k - 2], s1['l'][k - 1], s1['l'][k + 1], s1['l'][k + 2]): lo = float(s1['l'][k])
        if hi is None and s1['h'][k] > max(s1['h'][k - 2], s1['h'][k - 1], s1['h'][k + 1], s1['h'][k + 2]): hi = float(s1['h'][k])
        if lo is not None and hi is not None: break
    return lo, hi

def advance(cfg, pos, bars, s1=None, step=MIN15):
    """Prowadzi pozycję po zamkniętych świecach (t, o, h, l, c, v) o długości step (domyślnie M15, na żywo M1). Stop przed celem przy remisie, luka za stopem = otwarcie.
    Zwraca listę zdarzeń. Zasady: TP1 zamyka tp1_frac; po TP1 stop zostaje (after='orig') albo idzie za potwierdzonym swingiem H1 z buforem (after='trail_h1', nigdy na wejście i nigdy dalej)."""
    ev = []; d = pos['d']; r = pos['r_px']
    for (t, o, h, l, c, v) in bars:
        if pos['closed'] or t <= pos['last_t'] or t < pos['entry_t']: continue
        pos['last_t'] = t; pos['last_c'] = c
        adv = ((h - pos['entry']) if d > 0 else (pos['entry'] - l)) / r; adverse = ((pos['entry'] - l) if d > 0 else (h - pos['entry'])) / r
        if adv > pos['mfe_r']: pos['mfe_r'] = adv; pos['t_mfe'] = t
        pos['mae_r'] = max(pos['mae_r'], adverse)
        hit_stop = (l <= pos['stop']) if d > 0 else (h >= pos['stop'])
        if hit_stop:
            px = min(o, pos['stop']) if d > 0 else max(o, pos['stop'])
            _close(pos, t + step, px, 'stop' if not pos['tp1_done'] else 'stop_po_tp1'); ev.append(dict(type='stop', t=t + step, price=px)); break
        if pos['tp1_px'] is not None and not pos['tp1_done'] and ((h >= pos['tp1_px']) if d > 0 else (l <= pos['tp1_px'])):
            f = cfg['tp1_frac']; pos['realized_r'] += f * cfg['tp1_r']; pos['qty_left'] -= f; pos['tp1_done'] = True; ev.append(dict(type='TP1', t=t + step, price=pos['tp1_px']))
        if (h >= pos['tp2_px']) if d > 0 else (l <= pos['tp2_px']):
            _close(pos, t + step, pos['tp2_px'], 'tp2'); ev.append(dict(type='TP2', t=t + step, price=pos['tp2_px'])); break
        if pos['tp1_done'] and cfg.get('after') == 'trail_h1' and s1 is not None:
            lo, hi = h1_swings_confirmed(s1, t + step); cand = None
            if d > 0 and lo is not None: cand = lo * (1 - cfg['trail_buf'])
            if d < 0 and hi is not None: cand = hi * (1 + cfg['trail_buf'])
            if cand is not None and ((cand > pos['stop'] and cand < c) if d > 0 else (cand < pos['stop'] and cand > c)) and abs(cand - pos['entry']) / pos['entry'] > 0.0005:
                ev.append(dict(type='stop_przesuniety', t=t + step, price=cand, stary=pos['stop'])); pos['stop'] = cand
        if t + step - pos['entry_t'] >= cfg['hold_hours'] * H:
            _close(pos, t + step, c, 'czas'); ev.append(dict(type='czas', t=t + step, price=c)); break
    return ev

def _close(pos, t, px, kind):
    pos['closed'] = True; pos['exit_t'] = int(t); pos['exit_px'] = float(px); pos['kind'] = kind
    pos['realized_r'] += pos['qty_left'] * pos['d'] * (px - pos['entry']) / pos['r_px']; pos['qty_left'] = 0.0

def result_r(cfg, pos, funding_frac=0.0):
    """wynik w R po kosztach: koszt okrężny (fee_rt) przeliczony na R, funding (dodatni = płaci long) ze znakiem pozycji"""
    gross = pos['realized_r']; cost_r = cfg['fee_rt'] / pos['trig']['risk']; fund_r = pos['d'] * funding_frac / pos['trig']['risk']
    return gross, gross - cost_r - fund_r
