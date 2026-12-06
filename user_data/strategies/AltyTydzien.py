"""
AltyTydzien - daytrading altów na perpach USDT (Bitget futures) dla Freqtrade.

Reguły (przeniesione 1:1 z ręcznej procedury „analiza”):

Krok 0 - czy grać
  * Analiza raz dziennie o ANALYSIS_HOUR_UTC, tylko poniedziałek-piątek (UTC).
  * Kierunek: cena BTC względem otwarcia bieżącego tygodnia (poniedziałek 00:00 UTC).
    Nad otwarciem -> tylko longi, pod -> tylko shorty.
  * Siła: BTC musi być co najmniej MIN_BTC_DISTANCE (1%) od otwarcia tygodnia.

Krok 1 - wybór 3 par
  * Pula: perpy USDT z obrotem 24 h >= MIN_VOLUME_USDT, co najmniej MIN_HISTORY_DAYS dni
    historii D1, bez BTC/ETH/stablecoinów/złota i bez par z poprzedniej analizy.
  * Trzy miary w kierunku gry (dla shorta odwrócone):
      1. pozycja w zakresie 20 dni (z dzisiejszą świecą do teraz),
      2. (P - EMA20) / ATR14 D1, gdzie EMA20 = P*2/21 + EMA20 z wczoraj * 19/21,
      3. wynik 30 dni względem BTC.
  * Percentyl każdej miary w puli, suma, 3 najwyżej.

Krok 2 - wejście, stop, wyjście
  * Wejście po rynku na otwarciu kolejnej świecy H1.
  * Stop: ostatni potwierdzony fraktal H1 (4 świece z każdej strony) za ceną,
    plus 0,5 ATR14 H1, odległość w granicach 1-2,5 ATR14 H1 (brak fraktala -> 2,5 ATR).
  * Bez celu i bez przesuwania stopu, zamknięcie po rynku po 48 h.

Krok 3 - wielkość pozycji
  * Mnożnik zmienności w = średni ATR% D1 BTC z 120 dni / bieżący ATR% D1 BTC, w granicach 0,5-2.
  * Ryzyko analizy = RISK_PER_ANALYSIS (2%) kapitału * w, po równo na 3 pary.
  * Wartość pozycji = ryzyko pary / odległość stopu w %. Dźwignia maks. MAX_LEVERAGE.

Bezpieczeństwo
  * Stop wystawiony na giełdzie (config: stoploss_on_exchange).
  * MaxDrawdown: spadek kapitału o 40% od szczytu zatrzymuje nowe wejścia
    do ręcznego odblokowania (Telegram /unlock lub FreqUI).

To narzędzie do testów i automatyzacji, nie porada inwestycyjna.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from pandas import DataFrame

from freqtrade.data.history import load_pair_history
from freqtrade.enums import CandleType, RunMode
from freqtrade.persistence import Trade
from freqtrade.strategy import IStrategy, stoploss_from_absolute


logger = logging.getLogger(__name__)

# --- Parametry strategii (zmiany tylko po backteście i Twojej zgodzie) ---
BTC_PAIR = "BTC/USDT:USDT"
ANALYSIS_HOUR_UTC = 7  # 08:00 czasu polskiego zimą, 09:00 latem
MIN_BTC_DISTANCE = 0.01
MIN_VOLUME_USDT = 5_000_000
MIN_HISTORY_DAYS = 61
TOP_N = 5
PICKS = 3
EXCLUDED_BASES = {"BTC", "ETH", "USDC", "XAUT", "PAXG", "USDE", "FDUSD", "DAI", "TUSD"}
RISK_PER_ANALYSIS = 0.02
W_MIN, W_MAX = 0.5, 2.0
MAX_LEVERAGE = 3.0
HOLD_HOURS = 48
FRACTAL_SIDE = 4
FRACTAL_LOOKBACK = 120
STOP_BUFFER_ATR = 0.5
STOP_MIN_ATR, STOP_MAX_ATR = 1.0, 2.5


def base_of(pair: str) -> str:
    return pair.split("/")[0]


def is_excluded(pair: str) -> bool:
    base = base_of(pair)
    return base in EXCLUDED_BASES or base.startswith("NC")


def atr(df: DataFrame, period: int = 14) -> pd.Series:
    """ATR liczony średnią prostą z True Range (jak w ręcznych testach)."""
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.rolling(period).mean()


def resample_d1(h1: DataFrame) -> DataFrame:
    """Świece D1 (UTC) zbudowane ze świec H1."""
    h = h1[["date", "open", "high", "low", "close", "volume"]].copy()
    h["date"] = pd.to_datetime(h["date"], utc=True)
    d = (
        h.set_index("date")
        .resample("1D", label="left", closed="left")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        .dropna()
        .reset_index()
    )
    return d


def daily_stats(d1: DataFrame) -> DataFrame:
    """
    Statystyki z ZAMKNIĘTYCH dni D1, przesunięte tak, by wiersz o dacie D zawierał
    wartości znane na początku dnia D (czyli policzone do zamknięcia D-1).
    """
    d = d1[["date", "open", "high", "low", "close"]].copy()
    d["date"] = pd.to_datetime(d["date"], utc=True)
    d = d.set_index("date").sort_index()
    out = pd.DataFrame(index=d.index)
    out["hi20"] = d["high"].rolling(20).max()
    out["lo20"] = d["low"].rolling(20).min()
    out["ema20"] = d["close"].ewm(span=20, adjust=False).mean()
    out["atr14"] = atr(d.reset_index(), 14).to_numpy()
    out["close_prev"] = d["close"]
    # zamknięcie sprzed 30 dni względem dnia analizy D = zamknięcie D-30 = shift(29) na wierszu D-1
    out["close_30"] = d["close"].shift(29)
    out["hist_days"] = np.arange(1, len(d) + 1)
    # wiersz D-1 staje się dostępny w dniu D
    out.index = out.index + pd.Timedelta(days=1)
    return out


def pair_metrics(h1: DataFrame, d1: DataFrame) -> DataFrame:
    """Miary jednej pary dla każdej zamkniętej świecy H1 (indeks = czas zamknięcia świecy)."""
    h = h1[["date", "open", "high", "low", "close", "volume"]].copy()
    h["date"] = pd.to_datetime(h["date"], utc=True)
    h = h.sort_values("date").reset_index(drop=True)
    # czas zamknięcia świecy H1 = moment analizy
    h["t"] = h["date"] + pd.Timedelta(hours=1)
    # dzień, do którego należy świeca (wg czasu otwarcia)
    h["day"] = h["date"].dt.floor("D")
    h["day_high"] = h.groupby("day")["high"].cummax()
    h["day_low"] = h.groupby("day")["low"].cummin()
    h["vol24"] = (h["volume"] * h["close"]).rolling(24, min_periods=24).sum()
    h["atr_h1"] = atr(h, 14)

    ds = daily_stats(d1)
    h = h.merge(ds, left_on="day", right_index=True, how="left")

    p = h["close"]
    hi = np.maximum(h["hi20"], h["day_high"])
    lo = np.minimum(h["lo20"], h["day_low"])
    rng = (hi - lo).replace(0, np.nan)
    h["range_pos"] = (p - lo) / rng
    ema_now = p * 2 / 21 + h["ema20"] * 19 / 21
    h["trend"] = (p - ema_now) / h["atr14"]
    h["ret30"] = p / h["close_30"] - 1
    return h.set_index("t")


def fractal_stop(h1: DataFrame, idx: int, direction: str) -> float | None:
    """
    Stop dla wejścia po zamknięciu świecy o indeksie idx (pozycyjnie w h1).
    long: ostatni potwierdzony dołek fraktalny poniżej ceny, minus bufor 0,5 ATR H1.
    short: ostatni potwierdzony szczyt fraktalny powyżej ceny, plus bufor.
    Fraktal na świecy i jest potwierdzony po FRACTAL_SIDE świecach (i + 4 <= idx).
    """
    close = h1["close"].to_numpy()
    high = h1["high"].to_numpy()
    low = h1["low"].to_numpy()
    atr_h1 = atr(h1, 14).to_numpy()
    a = atr_h1[idx]
    if not np.isfinite(a) or a <= 0:
        return None
    price = close[idx]
    k = FRACTAL_SIDE
    level = None
    start = max(k, idx - FRACTAL_LOOKBACK)
    for i in range(idx - k, start - 1, -1):
        if i - k < 0:
            break
        if direction == "long":
            lv = low[i]
            if lv < price and lv < low[i - k : i].min() and lv < low[i + 1 : i + k + 1].min():
                level = lv
                break
        else:
            hv = high[i]
            if hv > price and hv > high[i - k : i].max() and hv > high[i + 1 : i + k + 1].max():
                level = hv
                break
    if level is None:
        dist = STOP_MAX_ATR * a
    else:
        dist = abs(price - level) + STOP_BUFFER_ATR * a
        dist = min(max(dist, STOP_MIN_ATR * a), STOP_MAX_ATR * a)
    return price - dist if direction == "long" else price + dist


def btc_context(btc_h1: DataFrame, btc_d1: DataFrame) -> DataFrame:
    """Kierunek, siła i mnożnik zmienności w dla każdej zamkniętej świecy H1 BTC."""
    h = btc_h1[["date", "open", "close"]].copy()
    h["date"] = pd.to_datetime(h["date"], utc=True)
    h = h.sort_values("date").reset_index(drop=True)
    h["t"] = h["date"] + pd.Timedelta(hours=1)
    week = h["date"].dt.tz_convert(None).dt.to_period("W-SUN").dt.start_time.dt.tz_localize("UTC")
    h["week_open"] = h.groupby(week)["open"].transform("first")
    # Pierwsza świeca tygodnia musi być poniedziałkowa 00:00, inaczej brak danych o otwarciu
    first_date = h.groupby(week)["date"].transform("first")
    h.loc[first_date != week, "week_open"] = np.nan
    h["btc_dist"] = h["close"] / h["week_open"] - 1

    d = btc_d1[["date", "high", "low", "close"]].copy()
    d["date"] = pd.to_datetime(d["date"], utc=True)
    d = d.sort_values("date").reset_index(drop=True)
    d["atr_pct"] = atr(d, 14) / d["close"]
    d["atr_pct_mean120"] = d["atr_pct"].rolling(120).mean()
    d["w"] = (d["atr_pct_mean120"] / d["atr_pct"]).clip(W_MIN, W_MAX)
    w = d.set_index("date")["w"]
    w.index = w.index + pd.Timedelta(days=1)  # znane od początku następnego dnia
    h["day"] = h["date"].dt.floor("D")
    h = h.merge(w.rename("w"), left_on="day", right_index=True, how="left")
    h["btc_close"] = h["close"]
    return h.set_index("t")[["btc_close", "week_open", "btc_dist", "w"]]


def select_picks(
    metrics: dict[str, DataFrame],
    btc: DataFrame,
    analysis_hour: int = ANALYSIS_HOUR_UTC,
    hourly: bool = False,
    max_open: int = 9,
) -> DataFrame:
    """
    Zwraca tabelę wyborów: t (czas analizy), pair, direction, w, score, rank.

    Tryb dzienny (hourly=False): jedna analiza o analysis_hour, 3 pary, bez par z poprzedniej analizy.
    Tryb ciągły (hourly=True): analiza co godzinę pon-pt; wejście w pary z top 5, których nie
    gramy (żadnej pary dwa razy w ciągu HOLD_HOURS), tylko gdy są wolne miejsca (max_open).
    Wolne miejsca liczone konserwatywnie: pozycja zajmuje miejsce pełne 48 h.
    """
    weekday = btc.index.day_of_week < 5
    if hourly:
        times = btc.index[weekday]
    else:
        times = btc.index[(btc.index.hour == analysis_hour) & weekday]
    if not len(metrics):
        return pd.DataFrame(columns=["t", "pair", "direction", "w", "score", "rank"])

    cols = {}
    for name in ("range_pos", "trend", "ret30", "vol24", "hist_days", "close"):
        cols[name] = pd.DataFrame({p: m[name] for p, m in metrics.items()})

    rows = []
    previous: set[str] = set()
    active: dict[str, pd.Timestamp] = {}
    hold = pd.Timedelta(hours=HOLD_HOURS)
    for t in times:
        if hourly:
            active = {p: until for p, until in active.items() if until > t}
            free = max_open - len(active)
            if free <= 0:
                continue
            previous = set(active)
        b = btc.loc[t]
        if not np.isfinite(b["btc_dist"]) or abs(b["btc_dist"]) < MIN_BTC_DISTANCE:
            continue
        if not np.isfinite(b["w"]):
            continue
        direction = "long" if b["btc_dist"] > 0 else "short"
        if t not in cols["close"].index:
            continue
        rp = cols["range_pos"].loc[t]
        tr = cols["trend"].loc[t]
        r30 = cols["ret30"].loc[t]
        vol = cols["vol24"].loc[t]
        hist = cols["hist_days"].loc[t]
        btc_close_30 = btc_ret30_at(btc, t)
        if btc_close_30 is None:
            continue
        rel = r30 - btc_close_30
        ok = (
            (vol >= MIN_VOLUME_USDT)
            & (hist >= MIN_HISTORY_DAYS)
            & rp.notna()
            & tr.notna()
            & rel.notna()
        )
        pool = [p for p in ok[ok].index if not is_excluded(p) and p not in previous]
        if len(pool) < (1 if hourly else PICKS):
            continue
        sign = 1.0 if direction == "long" else -1.0
        m1 = rp[pool] if direction == "long" else 1 - rp[pool]
        m2 = sign * tr[pool]
        m3 = sign * rel[pool]
        score = m1.rank(pct=True) + m2.rank(pct=True) + m3.rank(pct=True)
        score = score.sort_values(ascending=False, kind="mergesort")
        top = score.head(TOP_N)
        if hourly:
            chosen = list(top.index[: min(PICKS, free)])
        else:
            chosen = list(top.index[:PICKS])
        for i, pair in enumerate(chosen):
            rows.append(
                {
                    "t": t,
                    "pair": pair,
                    "direction": direction,
                    "w": float(b["w"]),
                    "score": float(top[pair]),
                    "rank": i + 1,
                }
            )
        if hourly:
            for pair in chosen:
                active[pair] = t + hold
        else:
            previous = set(chosen)
    return pd.DataFrame(rows, columns=["t", "pair", "direction", "w", "score", "rank"])


def btc_ret30_at(btc: DataFrame, t: pd.Timestamp) -> float | None:
    v = btc.at[t, "btc_ret30"] if "btc_ret30" in btc.columns else np.nan
    return float(v) if np.isfinite(v) else None


class AltyTydzien(IStrategy):
    INTERFACE_VERSION = 3

    # False = jedna analiza dziennie o ANALYSIS_HOUR_UTC (jak ręczna „analiza”)
    hourly_scan = False

    timeframe = "1h"
    can_short = True
    # 150 świec: D1 dla EMA20/ATR i mnożnika w (120 + 14 dni), H1 dla fraktali (120 + 4)
    startup_candle_count = 150
    process_only_new_candles = True

    minimal_roi = {"0": 100.0}  # brak celu - wyjście tylko stopem albo po 48 h
    # Twarda granica bezpieczeństwa (z dźwignią 3x ~ 16% ruchu ceny); właściwy stop ustawia custom_stoploss
    stoploss = -0.5
    use_custom_stoploss = True
    trailing_stop = False
    use_exit_signal = True  # wymagane, by działał custom_exit (wyjście po 48 h); sygnałów wyjścia brak

    order_types = {
        "entry": "market",
        "exit": "market",
        "emergency_exit": "market",
        "force_entry": "market",
        "force_exit": "market",
        "stoploss": "market",
        "stoploss_on_exchange": True,
        "stoploss_on_exchange_interval": 60,
    }

    @property
    def protections(self):
        return [
            {
                # Spadek kapitału o 40% od szczytu (decyzja Igora 6.12.2026 po backteście) = koniec nowych wejść do ręcznego odblokowania
                "method": "MaxDrawdown",
                "calculation_mode": "equity",
                "lookback_period_candles": 24 * 365,
                "trade_limit": 1,
                "stop_duration_candles": 24 * 365 * 5,
                "max_allowed_drawdown": 0.40,
            }
        ]

    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self._picks_key = None
        self._picks = pd.DataFrame()
        self._h1_cache: dict[str, DataFrame] = {}
        self._full_h1: dict[str, DataFrame] = {}

    # ---------- dane ----------
    def informative_pairs(self):
        pairs = list(self.dp.current_whitelist()) if self.dp else []
        if BTC_PAIR not in pairs:
            pairs.append(BTC_PAIR)
        inf = [(p, "1d") for p in pairs]
        inf.append((BTC_PAIR, "1h"))
        return inf

    def _is_rwa(self, pair: str) -> bool:
        """Tokenizowane akcje, ETF-y i surowce (Bitget: isRwa) - nie są altami, pomijamy."""
        try:
            market = self.dp.market(pair) or {}
        except Exception:
            return False
        info = market.get("info") or {}
        return str(info.get("isRwa", "")).upper() in ("YES", "TRUE", "1")

    def _universe(self) -> list[str]:
        return [
            p for p in self.dp.current_whitelist() if p != BTC_PAIR and not self._is_rwa(p)
        ]

    def _is_backtest(self) -> bool:
        return self.dp.runmode in (RunMode.BACKTEST, RunMode.HYPEROPT)

    def _h1_d1(self, pair: str) -> tuple[DataFrame | None, DataFrame | None]:
        """
        Backtest: pełna historia H1 z dysku, D1 zbudowane z H1 (Bitget nie daje długiej historii D1).
        Live/dry-run: świeże H1 i D1 z giełdy (D1 z giełdy w UTC).
        """
        if self._is_backtest():
            if pair not in self._full_h1:
                h1 = load_pair_history(
                    pair=pair,
                    timeframe="1h",
                    datadir=self.config["datadir"],
                    fill_up_missing=False,
                    data_format=self.config.get("dataformat_ohlcv"),
                    candle_type=CandleType.FUTURES,
                )
                self._full_h1[pair] = h1
            h1 = self._full_h1[pair]
            if h1 is None or h1.empty:
                return None, None
            return h1, resample_d1(h1)
        h1 = self.dp.get_pair_dataframe(pair, "1h")
        d1 = self.dp.get_pair_dataframe(pair, "1d")
        if d1 is None or d1.empty or len(d1) < MIN_HISTORY_DAYS:
            d1 = resample_d1(h1) if h1 is not None and not h1.empty else d1
        return h1, d1

    def _ensure_picks(self) -> None:
        btc_h1, btc_d1 = self._h1_d1(BTC_PAIR)
        if btc_h1 is None or btc_h1.empty or btc_d1 is None or btc_d1.empty:
            self._picks = pd.DataFrame()
            return
        universe = self._universe()
        key = (str(btc_h1["date"].iloc[-1]), tuple(universe))
        if self._is_backtest():
            key = ("backtest", tuple(universe))
        if key == self._picks_key:
            return

        btc = btc_context(btc_h1, btc_d1)
        btc_m = pair_metrics(btc_h1, btc_d1)
        btc["btc_ret30"] = btc_m["ret30"]

        metrics = {}
        self._h1_cache = {}
        for pair in universe:
            h1, d1 = self._h1_d1(pair)
            if h1 is None or h1.empty or d1 is None or d1.empty:
                continue
            metrics[pair] = pair_metrics(h1, d1)
            self._h1_cache[pair] = h1
        self._picks = select_picks(
            metrics, btc, hourly=self.hourly_scan, max_open=int(self.config.get("max_open_trades", 9))
        )
        self._picks_key = key
        logger.info("Analiz z wyborem par: %d", self._picks["t"].nunique() if not self._picks.empty else 0)
        if not self._picks.empty:
            last = self._picks[self._picks["t"] == self._picks["t"].max()]
            logger.info(
                "Ostatnia analiza %s: %s",
                last["t"].iloc[0],
                ", ".join(f"{r.pair} ({r.direction})" for r in last.itertuples()),
            )

    # ---------- sygnały ----------
    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        pair = metadata["pair"]
        self._ensure_picks()
        dataframe["pick_dir"] = 0
        dataframe["pick_w"] = np.nan
        dataframe["pick_stop"] = np.nan
        if self._picks.empty:
            return dataframe
        mine = self._picks[self._picks["pair"] == pair]
        if mine.empty:
            return dataframe
        # sygnał na świecy, której zamknięcie = czas analizy (date = t - 1h)
        dates = pd.to_datetime(dataframe["date"], utc=True)
        pos_by_date = pd.Series(np.arange(len(dataframe)), index=dates)
        for r in mine.itertuples():
            d = r.t - pd.Timedelta(hours=1)
            if d not in pos_by_date.index:
                continue
            idx = int(pos_by_date[d])
            stop = fractal_stop(dataframe, idx, r.direction)
            if stop is None:
                continue
            dataframe.iat[idx, dataframe.columns.get_loc("pick_dir")] = (
                1 if r.direction == "long" else -1
            )
            dataframe.iat[idx, dataframe.columns.get_loc("pick_w")] = r.w
            dataframe.iat[idx, dataframe.columns.get_loc("pick_stop")] = stop
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["pick_dir"] == 1, ["enter_long", "enter_tag"]] = (1, "alty_long")
        dataframe.loc[dataframe["pick_dir"] == -1, ["enter_short", "enter_tag"]] = (1, "alty_short")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    # ---------- pomocnicze ----------
    def _signal_row(self, pair: str, entry_time: datetime):
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if df is None or df.empty:
            return None
        sig_date = pd.Timestamp(entry_time).tz_convert("UTC").floor("h") - pd.Timedelta(hours=1)
        rows = df[(pd.to_datetime(df["date"], utc=True) == sig_date) & (df["pick_dir"] != 0)]
        if rows.empty:
            return None
        return rows.iloc[-1]

    # ---------- callbacki ----------
    def leverage(self, pair, current_time, current_rate, proposed_leverage, max_leverage,
                 entry_tag, side, **kwargs) -> float:
        return min(MAX_LEVERAGE, max_leverage)

    def custom_stake_amount(self, pair, current_time, current_rate, proposed_stake, min_stake,
                            max_stake, leverage, entry_tag, side, **kwargs) -> float:
        row = self._signal_row(pair, current_time)
        if row is None:
            return 0
        stop = float(row["pick_stop"])
        stop_pct = abs(current_rate - stop) / current_rate
        if stop_pct <= 0:
            return 0
        equity = self.wallets.get_total_stake_amount()
        risk = RISK_PER_ANALYSIS * float(row["pick_w"]) / PICKS * equity
        notional = risk / stop_pct
        stake = notional / max(leverage, 1.0)
        if min_stake is not None and stake < min_stake:
            logger.info("%s: pozycja %.2f USDT poniżej minimum giełdy %.2f - pomijam", pair, stake, min_stake)
            return 0
        return min(stake, max_stake)

    def order_filled(self, pair: str, trade: Trade, order, current_time: datetime, **kwargs) -> None:
        if order.ft_order_side == trade.entry_side and trade.get_custom_data("stop_price") is None:
            row = self._signal_row(pair, trade.open_date_utc)
            if row is not None:
                trade.set_custom_data("stop_price", float(row["pick_stop"]))

    def custom_stoploss(self, pair: str, trade: Trade, current_time: datetime, current_rate: float,
                        current_profit: float, after_fill: bool, **kwargs) -> float | None:
        stop = trade.get_custom_data("stop_price")
        if stop is None:
            row = self._signal_row(pair, trade.open_date_utc)
            if row is None:
                return None
            stop = float(row["pick_stop"])
            trade.set_custom_data("stop_price", stop)
        sl = stoploss_from_absolute(stop, current_rate, is_short=trade.is_short, leverage=trade.leverage)
        # 0 = cena już za stopem -> stop tuż przy bieżącej cenie, pozycja zostanie zamknięta
        return max(sl, 0.0001)

    def custom_exit(self, pair: str, trade: Trade, current_time: datetime, current_rate: float,
                    current_profit: float, **kwargs):
        if current_time - trade.open_date_utc >= timedelta(hours=HOLD_HOURS):
            return "czas_48h"
        return None


class AltySkan(AltyTydzien):
    """
    Ta sama strategia w trybie ciągłym: ranking liczony co godzinę (pon-pt),
    wejście w parę z top 5, gdy jest wolne miejsce. Ryzyko na pozycję bez zmian
    (2% x w / 3), maks. max_open_trades pozycji naraz.
    """

    hourly_scan = True
