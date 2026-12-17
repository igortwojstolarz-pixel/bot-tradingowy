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
