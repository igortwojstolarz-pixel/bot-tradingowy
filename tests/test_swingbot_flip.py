"""Swingbot, tryb góra-dół bota e (epoka 3): wielkość pozycji ze stałego depozytu, cel bez minimum, odwracanie na strefie docelowej, czekanie po stopie.
Sztuczne dane, bez sieci."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'narzedzia'))
from swingbot import engine as E  # noqa: E402
from swingbot.runner import Bot, load_config  # noqa: E402

CFG = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'narzedzia', 'swingbot', 'configs', 'btc_touch_e.json')
T0 = 1_800_000_000_000


def trig(**kw):
    x = dict(j=0, t=T0, d=1, tf='h1', trend=0, entry=100.0, stop=98.0, risk=0.02, width=0.01, ab=1000.0, share=0.3, srcrv=2.0, age_h=0.0, nt=1, pen=0.1, wait=0,
             vrat=1.0, body=0.0, rngatr=1.0, spike=0, imp=0, lvdist=0.0, room=1.5, hour=0, dow=0, zbot=98.5, ztop=100.5)
    x.update(kw)
    return x


class _Feed:
    def funding_rate(self):
        return 0.0


class _Hub:
    pending = 0

    def __init__(self, trs):
        self.trs = trs
        self.feed = _Feed()
        self.m15 = []

    def signals(self, cfg, now):
        return self.trs, 3


def _bot(tmp_path, trs):
    return Bot(load_config(CFG), str(tmp_path), _Hub(trs))


def _state(**kw):
    st = dict(created_at=0, epoch=3, equity=1000.0, position=None, last_trig_t=0, paused_until=0, applied=[], n_trades=0, last_run=None, last_advice_t=0, initialized=True)
    st.update(kw)
    return st


def test_stala_dzwignia_i_depozyt():
    cfg = load_config(CFG)
    pos = E.new_position(cfg, trig(), 1000.0)
    assert pos['lev'] == 10 and pos['margin'] == 250.0 and pos['notional'] == 2500.0
    assert abs(pos['risk_usdt'] - 50.0) < 1e-9          # 2500 x stop 2%
    assert abs(pos['tp2_px'] - 103.0) < 1e-9            # cel = przeciwna strefa: 1,5R od wejścia przy R = 2


def test_cel_bez_minimum_ale_w_zasiegu():
    cfg = load_config(CFG)
    assert E.target_ok(cfg, trig(room=0.1))
    assert not E.target_ok(cfg, trig(room=10.0))        # brak przeciwnej strefy w zasięgu 10R


def test_odwrocenie_tylko_na_tej_samej_strefie_i_swiecy():
    flip = dict(d=-1, px=103.0, t=T0)
    assert E.is_flip(flip, trig(d=-1, zbot=103.0, t=T0))
    assert not E.is_flip(flip, trig(d=-1, zbot=104.0, t=T0))                 # inna strefa
    assert not E.is_flip(flip, trig(d=1, zbot=103.0, ztop=103.0, t=T0))      # ten sam kierunek co poprzednia pozycja
    assert not E.is_flip(flip, trig(d=-1, zbot=103.0, t=T0 + E.MIN15 + 1))   # za późno
    assert not E.is_flip(None, trig(d=-1, zbot=103.0))
    assert E.is_flip(dict(d=1, px=97.0, t=T0), trig(d=1, ztop=97.0, t=T0))   # krawędź długiego: górna krawędź strefy popytu


def test_po_stopie_czeka_na_nowe_dotkniecie(tmp_path):
    stare, nowe = trig(t=T0 - 60_000), trig(t=T0)
    st = _state(last_exit_t=T0)
    _bot(tmp_path, [stare])._enter(st, T0 + 60_000)
    assert st['position'] is None                                           # dotknięcie sprzed wyjścia nie liczy się
    st = _state(last_exit_t=T0)
    _bot(tmp_path, [nowe])._enter(st, T0 + 60_000)
    assert st['position'] is not None and st['position']['d'] == 1


def test_kolejne_dotkniecie_bez_odwrocenia_nie_wchodzi_a_odwrocenie_tak(tmp_path):
    powtorne = trig(d=-1, nt=3, zbot=103.0, ztop=104.0, entry=103.5, stop=105.0, risk=0.0145, room=2.0)
    st = _state()
    _bot(tmp_path, [powtorne])._enter(st, T0 + 60_000)
    assert st['position'] is None
    st = _state(flip=dict(d=-1, px=103.0, t=T0))
    b = _bot(tmp_path, [powtorne])
    b._enter(st, T0 + 60_000)
    assert st['position'] is not None and st['position']['d'] == -1 and st['flip'] is None
    wej = [json.loads(line) for line in open(os.path.join(str(tmp_path), 'btc_touch_e', 'events.jsonl'))]
    assert any(e['type'] == 'wejście' and e['odwrócenie'] is True for e in wej)


def test_reset_epoki_nie_odkladany_nowym_wejsciem(tmp_path):
    st = _state(epoch=2)                                                    # stara pozycja właśnie się zamknęła, epoka w configu jest już nowsza
    _bot(tmp_path, [trig()])._enter(st, T0 + 60_000)
    assert st['position'] is None


# ---------------------------------------------------------------- dyn_flip: zamknięcie i odwrócenie na każdej przeciwnej strefie (31.12.2026)
CFG_A = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'narzedzia', 'swingbot', 'configs', 'btc_choch_a.json')


def _long_pos():
    return E.new_position(load_config(CFG), trig(t=T0), 1000.0)          # long 100, stop 98, cel z wejścia 103


def _podaz(dt_min=30, **kw):
    x = dict(d=-1, t=T0 + dt_min * 60_000, entry=105.0, stop=107.5, risk=0.0238, zbot=104.0, ztop=106.0, nt=1, room=3.0)
    x.update(kw)
    return trig(**x)


def _events(tmp_path):
    return [json.loads(line) for line in open(os.path.join(str(tmp_path), 'btc_touch_e', 'events.jsonl'))]


def test_dyn_flip_wlaczony_tylko_w_configu_e():
    assert load_config(CFG).get('dyn_flip') is True
    assert load_config(CFG_A).get('dyn_flip') is False


def test_dyn_flip_zamyka_na_nowej_strefie_i_odwraca(tmp_path):
    x = _podaz()                                      # strefa podaży 104-106 powstała po wejściu; cel z wejścia (103) jest bliżej, ale liczy się dotknięcie tej nowej strefy
    st = _state(position=_long_pos(), last_trig_t=T0, dyn_t=T0)
    b = _bot(tmp_path, [x]); now = x['t'] + 60_000
    b._dyn_flip(st, now)
    assert st['position'] is None and st['n_trades'] == 1
    assert st['last_exit_t'] == x['t'] and st['flip'] == dict(d=-1, px=104.0, t=x['t'])
    tr = list(__import__('csv').DictReader(open(os.path.join(str(tmp_path), 'btc_touch_e', 'trades.csv'))))
    assert tr[0]['rodzaj'] == 'strefa' and tr[0]['kierunek'] == 'long' and abs(float(tr[0]['wynik_R_brutto']) - 2.5) < 1e-6          # wyjście po 105 przy wejściu 100 i R = 2
    assert tr[0]['przyczyna'] == 'cel'
    b._enter(st, now)                                  # odwrócenie zwykłą drogą: ta sama strefa, ta sama świeca
    assert st['position'] is not None and st['position']['d'] == -1 and st['flip'] is None
    assert any(e['type'] == 'wejście' and e['odwrócenie'] is True for e in _events(tmp_path))
    assert any(e['type'] == 'strefa' for e in _events(tmp_path))


def test_dyn_flip_przegapione_nie_goni_i_nie_loguje_dwa_razy(tmp_path):
    x = _podaz()
    st = _state(position=_long_pos(), last_trig_t=T0, dyn_t=T0)
    b = _bot(tmp_path, [x]); now = x['t'] + 11 * 60_000          # ponad max_entry_lag_min (10)
    b._dyn_flip(st, now); b._dyn_flip(st, now + 60_000)
    assert st['position'] is not None and not st['position']['closed']
    assert [e['type'] for e in _events(tmp_path)].count('pominięte_zamknięcie') == 1


def test_dyn_flip_ignoruje_sygnaly_zgodne_z_pozycja_i_sprzed_wejscia(tmp_path):
    zgodny = trig(d=1, t=T0 + 30 * 60_000)             # kolejne dotknięcie strefy popytu przy otwartym longu
    sprzed = _podaz(dt_min=-5)                         # dotknięcie podaży przed wejściem
    st = _state(position=_long_pos(), last_trig_t=T0)
    _bot(tmp_path, [zgodny, sprzed])._dyn_flip(st, T0 + 31 * 60_000)
    assert st['position'] is not None and not st['position']['closed']


def test_dyn_flip_nie_rusza_botow_bez_flagi_i_pozycji_na_pauzie(tmp_path):
    x = _podaz()
    cfg_bez = load_config(CFG); cfg_bez['dyn_flip'] = False
    st = _state(position=_long_pos(), last_trig_t=T0)
    Bot(cfg_bez, str(tmp_path), _Hub([x]))._dyn_flip(st, x['t'] + 60_000)
    assert not st['position']['closed']
    st = _state(position=_long_pos(), last_trig_t=T0, paused_until=x['t'] + 3_600_000)
    _bot(tmp_path, [x])._dyn_flip(st, x['t'] + 60_000)
    assert not st['position']['closed']
    st = _state(position=_long_pos(), last_trig_t=T0, epoch=2)          # pozycja ze starej epoki jedzie starymi zasadami
    _bot(tmp_path, [x])._dyn_flip(st, x['t'] + 60_000)
    assert not st['position']['closed']


def test_dyn_flip_zamyka_nawet_gdy_odwrocenie_nie_przejdzie_filtrow(tmp_path):
    x = _podaz(room=10.0)                              # brak strefy popytu w zasięgu 10R: pozycja zamknięta, wejścia w drugą stronę nie będzie
    st = _state(position=_long_pos(), last_trig_t=T0)
    b = _bot(tmp_path, [x]); now = x['t'] + 60_000
    b._dyn_flip(st, now); b._enter(st, now)
    assert st['position'] is None
    assert any(e['type'] == 'pominięte_miejsce' for e in _events(tmp_path))


def test_dyn_flip_pierwszy_przebieg_po_wdrozeniu_pomija_stare_dotkniecia_bez_wpisow(tmp_path):
    stare = _podaz(dt_min=30)                          # dotknięcie sprzed wdrożenia reguły (brak dyn_t w stanie)
    st = _state(position=_long_pos(), last_trig_t=T0)
    b = _bot(tmp_path, [stare]); now = stare['t'] + 5 * 3_600_000
    b._dyn_flip(st, now)
    assert not st['position']['closed'] and st['dyn_t'] > stare['t']
    typy = [e['type'] for e in _events(tmp_path)]
    assert typy == ['dyn_flip_start']                  # jeden wpis, bez lawiny „pominięte_zamknięcie”
    swieze = _podaz(dt_min=300 + 60 * 5)               # świeże dotknięcie po wdrożeniu zamyka pozycję
    b2 = _bot(tmp_path, [stare, swieze]); b2._dyn_flip(st, swieze['t'] + 60_000)
    assert st['position'] is None and st['last_exit_t'] == swieze['t']
