"""
Testy logiki strategii na sztucznych danych (bez giełdy i bez internetu).

Najważniejszy test: brak zaglądania w przyszłość - wybory policzone na pełnych danych
muszą być identyczne z wyborami policzonymi na danych uciętych w momencie analizy.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "user_data" / "strategies"))

import AltyTydzien as S  # noqa: E402


def make_h1(seed: int, start="2025-01-01", days=200, drift=0.0, price=10.0, vol_usdt=20e6):
    rng = np.random.default_rng(seed)
    n = days * 24
    dates = pd.date_range(start, periods=n, freq="h", tz="UTC")
    rets = rng.normal(drift, 0.01, n)
    close = price * np.exp(np.cumsum(rets))
    open_ = np.r_[price, close[:-1]]
    spread = np.abs(rng.normal(0, 0.004, n))
    high = np.maximum(open_, close) * (1 + spread)
    low = np.minimum(open_, close) * (1 - spread)
    volume = vol_usdt / 24 / close
    return pd.DataFrame(
        {"date": dates, "open": open_, "high": high, "low": low, "close": close, "volume": volume}
    )


def to_d1(h1: pd.DataFrame) -> pd.DataFrame:
    d = (
        h1.set_index("date")
        .resample("1D")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        .dropna()
        .reset_index()
    )
    return d


@pytest.fixture(scope="module")
def market():
    btc = make_h1(0, drift=0.0004, price=60000, vol_usdt=1e9)
    pairs = {f"A{i}/USDT:USDT": make_h1(i + 1, drift=(i - 6) * 0.0001) for i in range(12)}
    pairs["ILLQ/USDT:USDT"] = make_h1(99, vol_usdt=1e6)  # za mały obrót
    pairs["NEW/USDT:USDT"] = make_h1(98, start="2025-06-01", days=48)  # za krótka historia
    pairs["ETH/USDT:USDT"] = make_h1(97, price=3000, vol_usdt=5e8)  # wykluczony
    return btc, pairs


def picks_for(btc_h1, pairs, cut=None):
    def c(df):
        return df if cut is None else df[df["date"] < cut].reset_index(drop=True)

    b1 = c(btc_h1)
    btc = S.btc_context(b1, to_d1(b1))
    btc["btc_ret30"] = S.pair_metrics(b1, to_d1(b1))["ret30"]
    metrics = {p: S.pair_metrics(c(h), to_d1(c(h))) for p, h in pairs.items() if len(c(h))}
    return S.select_picks(metrics, btc)


def test_picks_basic_rules(market):
    btc, pairs = market
    picks = picks_for(btc, pairs)
    assert not picks.empty
    # 3 pary na analizę, tylko w dni robocze o ustalonej godzinie
    per = picks.groupby("t").size()
    assert (per == S.PICKS).all()
    assert (picks["t"].dt.day_of_week < 5).all()
    assert (picks["t"].dt.hour == S.ANALYSIS_HOUR_UTC).all()
    # wykluczenia
    assert not picks["pair"].isin(["ILLQ/USDT:USDT", "ETH/USDT:USDT"]).any()
    # mnożnik w granicach
    assert picks["w"].between(S.W_MIN, S.W_MAX).all()
    # jeden kierunek na analizę
    assert (picks.groupby("t")["direction"].nunique() == 1).all()


def test_no_repeat_from_previous_analysis(market):
    btc, pairs = market
    picks = picks_for(btc, pairs)
    times = sorted(picks["t"].unique())
    for a, b in zip(times, times[1:]):
        prev = set(picks.loc[picks["t"] == a, "pair"])
        cur = set(picks.loc[picks["t"] == b, "pair"])
        assert not (prev & cur)


def test_direction_matches_btc_week(market):
    btc, pairs = market
    ctx = S.btc_context(btc, to_d1(btc))
    picks = picks_for(btc, pairs)
    for t, g in picks.groupby("t"):
        dist = ctx.loc[t, "btc_dist"]
        assert abs(dist) >= S.MIN_BTC_DISTANCE
        assert g["direction"].iloc[0] == ("long" if dist > 0 else "short")


def test_new_listing_needs_history(market):
    btc, pairs = market
    picks = picks_for(btc, pairs)
    new = picks[picks["pair"] == "NEW/USDT:USDT"]
    first_ok = pd.Timestamp("2025-06-01", tz="UTC") + pd.Timedelta(days=S.MIN_HISTORY_DAYS - 1)
    assert (new["t"] >= first_ok).all()


def test_no_lookahead(market):
    btc, pairs = market
    full = picks_for(btc, pairs)
    times = sorted(full["t"].unique())
    # kilka analiz z różnych miejsc historii
    for t in [times[3], times[len(times) // 2], times[-2]]:
        # dane do momentu analizy: świece otwarte przed t (ostatnia zamyka się dokładnie o t)
        cut_picks = picks_for(btc, pairs, cut=t)
        a = full[full["t"] <= t].reset_index(drop=True)
        b = cut_picks.reset_index(drop=True)
        pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9)


def test_fractal_stop_bounds(market):
    _, pairs = market
    h1 = pairs["A3/USDT:USDT"]
    a = S.atr(h1, 14).to_numpy()
    for idx in range(300, len(h1), 97):
        price = h1["close"].iloc[idx]
        for direction in ("long", "short"):
            stop = S.fractal_stop(h1, idx, direction)
            dist = abs(price - stop) / a[idx]
            assert S.STOP_MIN_ATR - 1e-9 <= dist <= S.STOP_MAX_ATR + 1e-9
            if direction == "long":
                assert stop < price
            else:
                assert stop > price


def test_fractal_stop_uses_only_past(market):
    _, pairs = market
    h1 = pairs["A5/USDT:USDT"]
    idx = 1000
    full = S.fractal_stop(h1, idx, "long")
    cut = S.fractal_stop(h1.iloc[: idx + 1].reset_index(drop=True), idx, "long")
    assert full == pytest.approx(cut)


def test_position_size_formula():
    # 100 USDT konta, w = 1, stop 3% -> ryzyko 0,667 USDT, pozycja ~22,2 USDT, marża przy 3x ~7,4
    equity, w, stop_pct = 100.0, 1.0, 0.03
    risk = S.RISK_PER_ANALYSIS * w / S.PICKS * equity
    notional = risk / stop_pct
    assert risk == pytest.approx(0.6667, rel=1e-3)
    assert notional == pytest.approx(22.22, rel=1e-3)
    assert notional / S.MAX_LEVERAGE == pytest.approx(7.41, rel=1e-3)


def hourly_picks(btc_h1, pairs, cut=None, max_open=9):
    def c(df):
        return df if cut is None else df[df["date"] < cut].reset_index(drop=True)

    b1 = c(btc_h1)
    btc = S.btc_context(b1, to_d1(b1))
    btc["btc_ret30"] = S.pair_metrics(b1, to_d1(b1))["ret30"]
    metrics = {p: S.pair_metrics(c(h), to_d1(c(h))) for p, h in pairs.items() if len(c(h))}
    return S.select_picks(metrics, btc, hourly=True, max_open=max_open)


def test_hourly_scan_rules(market):
    btc, pairs = market
    picks = hourly_picks(btc, pairs, max_open=9)
    assert not picks.empty
    assert (picks["t"].dt.day_of_week < 5).all()
    assert picks["t"].dt.hour.nunique() > 1  # wejścia w różnych godzinach
    hold = pd.Timedelta(hours=S.HOLD_HOURS)
    # ta sama para nie wraca przed upływem 48 h
    for _, g in picks.groupby("pair"):
        assert (g["t"].sort_values().diff().dropna() >= hold).all()
    # nigdy więcej niż max_open pozycji naraz
    for t in picks["t"].unique():
        live = picks[(picks["t"] <= t) & (picks["t"] + hold > t)]
        assert len(live) <= 9


def test_hourly_no_lookahead(market):
    btc, pairs = market
    full = hourly_picks(btc, pairs)
    times = sorted(full["t"].unique())
    for t in [times[5], times[len(times) // 2]]:
        a = full[full["t"] <= t].reset_index(drop=True)
        b = hourly_picks(btc, pairs, cut=t).reset_index(drop=True)
        pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9)
