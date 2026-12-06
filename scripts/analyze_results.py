"""
Wyniki backtestu w R (R = ryzyko pozycji w chwili wejścia = wielkość × |wejście − stop|).

Użycie: python scripts/analyze_results.py user_data/backtest_results [etykieta]
"""

import sys

import numpy as np
import pandas as pd

from freqtrade.data.btanalysis import load_backtest_data


def max_streak(losses: pd.Series) -> int:
    best = cur = 0
    for x in losses:
        cur = cur + 1 if x else 0
        best = max(best, cur)
    return best


def main() -> None:
    path = sys.argv[1]
    label = sys.argv[2] if len(sys.argv) > 2 else ""
    t = load_backtest_data(path)
    if t.empty:
        print("Brak transakcji")
        return
    t = t.sort_values("open_date").reset_index(drop=True)
    risk = t["amount"] * (t["open_rate"] - t["stop_loss_abs"]).abs()
    t["R"] = t["profit_abs"] / risk.replace(0, np.nan)
    t["rok"] = pd.to_datetime(t["open_date"]).dt.year
    eq = t["R"].cumsum()
    dd_r = (eq.cummax() - eq).max()

    print(f"\n=== Wyniki w R {label} ===")
    print(f"Transakcji: {len(t)}, średnio {t['R'].mean():+.3f}R, suma {t['R'].sum():+.1f}R, "
          f"trafność {(t['R'] > 0).mean():.1%}")
    print(f"Najdłuższa seria strat: {max_streak(t['R'] < 0)}, największe obsunięcie: {dd_r:.1f}R")
    print(f"Najgorsza transakcja: {t['R'].min():+.2f}R ({t.loc[t['R'].idxmin(), 'pair']}), "
          f"najlepsza: {t['R'].max():+.2f}R")
    print(f"Transakcji gorszych niż -1,5R (poślizg za stopem): {(t['R'] < -1.5).sum()}")
    by = t.groupby("rok")["R"].agg(["count", "mean", "sum"])
    by["trafność"] = t.groupby("rok")["R"].apply(lambda r: (r > 0).mean())
    print("\nPo latach:")
    print(by.round(3).to_string())
    by_dir = t.groupby("is_short")["R"].agg(["count", "mean", "sum"]).rename(index={False: "long", True: "short"})
    print("\nKierunek:")
    print(by_dir.round(3).to_string())
    by_exit = t.groupby("exit_reason")["R"].agg(["count", "mean", "sum"])
    print("\nWyjścia:")
    print(by_exit.round(3).to_string())
    worst = t.nsmallest(5, "R")[["pair", "open_date", "close_date", "is_short", "open_rate", "stop_loss_abs", "close_rate", "R"]]
    print("\nNajgorsze transakcje:")
    print(worst.to_string(index=False))


if __name__ == "__main__":
    main()
