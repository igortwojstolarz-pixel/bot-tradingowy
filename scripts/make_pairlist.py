"""
Tworzy listę par do backtestu: perpy USDT na Bitget z obrotem 24 h >= progu.

Uwaga: to pary płynne DZIŚ, więc backtest jest zawyżony (survivorship bias),
tak samo jak w ręcznych testach na BingX.

Użycie: python scripts/make_pairlist.py [min_volume_usdt] > user_data/config.pairs.json
"""

import json
import sys

import ccxt

EXCLUDED = {"BTC", "ETH", "USDC", "XAUT", "PAXG", "USDE", "FDUSD", "DAI", "TUSD"}


def is_rwa(market: dict) -> bool:
    """Tokenizowane akcje, ETF-y i surowce na Bitget (pole isRwa w danych kontraktu)."""
    info = market.get("info") or {}
    return str(info.get("isRwa", "")).upper() in ("YES", "TRUE", "1")


def main() -> None:
    min_vol = float(sys.argv[1]) if len(sys.argv) > 1 else 5_000_000
    ex = ccxt.bitget({"options": {"defaultType": "swap"}})
    markets = ex.load_markets()
    tickers = ex.fetch_tickers(params={"productType": "USDT-FUTURES"})
    for probe in ("NVDA/USDT:USDT", "SOL/USDT:USDT"):
        if probe in markets:
            print(f"info {probe}: {markets[probe].get('info')}", file=sys.stderr)
    pairs = []
    skipped_rwa = []
    for sym, m in markets.items():
        if not (m.get("swap") and m.get("linear") and m.get("quote") == "USDT" and m.get("settle") == "USDT"):
            continue
        if not m.get("active", True) or m["base"] in EXCLUDED or m["base"].startswith("NC"):
            continue
        if is_rwa(m):
            skipped_rwa.append(sym)
            continue
        t = tickers.get(sym) or {}
        qv = t.get("quoteVolume") or 0
        if qv >= min_vol:
            pairs.append((qv, sym))
    pairs.sort(reverse=True)
    print(f"Pominięte akcje/surowce (RWA): {len(skipped_rwa)}", file=sys.stderr)
    print(f"Par z obrotem >= {min_vol:,.0f} USDT: {len(pairs)}", file=sys.stderr)
    json.dump({"exchange": {"pair_whitelist": [s for _, s in pairs]}}, sys.stdout, indent=2)


if __name__ == "__main__":
    main()
