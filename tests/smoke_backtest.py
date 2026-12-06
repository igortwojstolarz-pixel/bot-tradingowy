"""
Pełny backtest Freqtrade na SZTUCZNYCH danych, bez internetu (giełda podmieniona).
Sprawdza, że cała ścieżka bota działa: sygnały, wielkość pozycji, stop, wyjście po 48 h.
Wyniki finansowe z tego testu nic nie znaczą.

Użycie: python tests/smoke_backtest.py [AltyTydzien|AltySkan]
"""

import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import PropertyMock, patch

import ccxt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_strategy import make_h1, to_d1  # noqa: E402

from freqtrade.data.btanalysis import load_backtest_data  # noqa: E402
from freqtrade.exchange import Exchange  # noqa: E402
from freqtrade.main import main  # noqa: E402


def write_data(datadir: Path) -> dict:
    fut = datadir / "futures"
    fut.mkdir(parents=True, exist_ok=True)
    pairs = {"BTC/USDT:USDT": make_h1(0, drift=0.0004, price=60000, vol_usdt=1e9, days=260)}
    for i in range(12):
        pairs[f"A{i}/USDT:USDT"] = make_h1(i + 1, drift=(i - 6) * 0.0001, days=260)

    def fn(pair, tf, ct="futures"):
        base = pair.split("/")[0]
        return fut / f"{base}_USDT_USDT-{tf}-{ct}.feather"

    for p, h in pairs.items():
        h.to_feather(fn(p, "1h"))
        to_d1(h).to_feather(fn(p, "1d"))
        h.to_feather(fn(p, "1h", "mark"))
        fr = pd.DataFrame(
            {
                "date": pd.date_range(h.date.iloc[0], h.date.iloc[-1], freq="1h"),
                "open": 0.0001, "high": 0.0001, "low": 0.0001, "close": 0.0001, "volume": 0.0,
            }
        )
        fr.to_feather(fn(p, "1h", "funding_rate"))
        fr.to_feather(fn(p, "8h", "funding_rate"))
    return pairs


def fake_markets(pairs) -> dict:
    out = {}
    for p in pairs:
        b = p.split("/")[0]
        out[p] = {
            "id": b + "USDT", "symbol": p, "base": b, "quote": "USDT", "settle": "USDT",
            "baseId": b, "quoteId": "USDT", "settleId": "USDT", "type": "swap", "spot": False,
            "margin": False, "swap": True, "future": False, "option": False, "active": True,
            "contract": True, "linear": True, "inverse": False, "contractSize": 1.0,
            "precision": {"amount": 0.0001, "price": 0.00001},
            "limits": {"amount": {"min": 0.0001, "max": None}, "cost": {"min": 5.0, "max": None},
                       "leverage": {"min": 1, "max": 50}},
            "taker": 0.0006, "maker": 0.0002, "info": {},
        }
    return out


def run(strategy: str = "AltyTydzien") -> pd.DataFrame:
    tmp = Path(tempfile.mkdtemp())
    pairs = write_data(tmp / "data")
    markets = fake_markets(pairs)
    tiers = {p: [{"minNotional": 0, "maxNotional": 1e9, "maintenanceMarginRate": 0.01,
                  "maxLeverage": 50, "maintAmt": 0}] for p in markets}
    (tmp / "pairs.json").write_text(
        json.dumps({"exchange": {"pair_whitelist": [p for p in pairs if not p.startswith("BTC")]}})
    )
    results = tmp / "results"
    results.mkdir()
    with patch.object(Exchange, "markets", new_callable=PropertyMock, return_value=markets), \
            patch.object(Exchange, "reload_markets", lambda *a, **k: None), \
            patch.object(Exchange, "_init_ccxt", lambda *a, **k: ccxt.bitget()), \
            patch.object(Exchange, "validate_config", lambda *a, **k: None), \
            patch.object(Exchange, "get_max_leverage", lambda *a, **k: 50.0), \
            patch.object(Exchange, "get_fee", lambda *a, **k: 0.0006), \
            patch.object(Exchange, "fill_leverage_tiers",
                         lambda self, *a, **k: setattr(self, "_leverage_tiers", tiers)):
        try:
            main([
                "backtesting", "--userdir", str(ROOT / "user_data"), "--datadir", str(tmp / "data"),
                "-c", str(ROOT / "user_data/config.json"),
                "-c", str(ROOT / "user_data/config.backtest.json"),
                "-c", str(tmp / "pairs.json"),
                "--strategy", strategy,
                "--timerange", "20250601-", "--fee", "0.0006", "--cache", "none",
                "--export", "trades", "--backtest-directory", str(results),
            ])
        except SystemExit as e:
            if e.code not in (0, None):
                raise
    return load_backtest_data(results)


if __name__ == "__main__":
    strategy = sys.argv[1] if len(sys.argv) > 1 else "AltyTydzien"
    trades = run(strategy)
    print(f"Transakcji: {len(trades)}")
    print(trades["exit_reason"].value_counts().to_string())
    assert len(trades) > 20, "za mało transakcji"
    dur = pd.to_datetime(trades["close_date"]) - pd.to_datetime(trades["open_date"])
    assert dur.max() <= pd.Timedelta(hours=48), f"pozycja dłuższa niż 48 h: {dur.max()}"
    assert (trades["leverage"] <= 3.0 + 1e-9).all(), "dźwignia powyżej 3x"
    assert "czas_48h" in set(trades["exit_reason"]), "brak wyjść po 48 h"
    opened = pd.to_datetime(trades["open_date"])
    assert (opened.dt.day_of_week < 5).all(), "wejście w weekend"
    if strategy == "AltyTydzien":
        assert (opened.dt.hour == 7).all(), "wejście poza godziną analizy"
    print("OK: smoke backtest przeszedł")
