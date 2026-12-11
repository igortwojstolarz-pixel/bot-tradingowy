# nlbot: papierowy bot shortów na nowych listingach (Bitget)

Tryb: **tylko papier**. Bot nie składa zleceń, nie ma kluczy API, korzysta wyłącznie z publicznych danych rynkowych.
Przełączenie na prawdziwe pieniądze to osobny krok, którego tu nie ma (dodałoby się go jako osobny moduł z kluczami spoza repozytorium, bez praw do wypłat i z ograniczeniem IP).

## Co robi
1. Co przebieg sprawdza listę kontraktów perpetual USDT na Bitget i wyłapuje nowe (pole `openTime`, bez RWA / akcji tokenizowanych).
2. Po 24 h od startu kontraktu, jeśli spot istniał w tej chwili i wystartował w granicach ±1 dnia od perpa (reguła `strict`), otwiera papierowy SHORT: cena = otwarcie świecy 5m.
3. Prowadzi pozycję świeca po świecy dokładnie jak w teście: stop pierwszy przy remisie, luka za stopem = otwarcie, cel, ewentualnie TP1 / BE / trailing, koniec po 30 dniach.
4. Po zamknięciu dolicza koszty (jak w teście) i funding z historii Bitget, zapisuje transakcję.
5. Loguje do przodu open interest (bieżący snapshot co przebieg) dla obserwowanych kontraktów i stan BTC (D1 i H4 względem EMA20) w chwili wejścia, żeby później sprawdzić filtry.

## Uruchamianie
    python3 run_bots.py --bots bots --out out --once          # jeden przebieg wszystkich włączonych botów, równolegle
    python3 run_bots.py --bots bots --out out --loop 300      # co 5 minut
    python3 run_bots.py --bots bots --out out --status
    python3 run_replay.py bots/bitget_short_a.json --rule strict --data data/perpnew   # historia z CSV
Bot powinien być uruchamiany co ok. 5 minut. Przy opóźnieniu większym niż `max_entry_lag_min` wejście jest oznaczone jako spóźnione (cena z bieżącej świecy), po `skip_after_min` kontrakt jest pomijany (przegapione = pomijamy).

## Kilka botów jednocześnie
Każdy plik JSON w `bots/` to osobny bot z unikalną nazwą i własnym katalogiem `out/<nazwa>/` (`state.json`, `trades.csv`, `events.jsonl`, `oi_log.csv`).
- Blokada pliku: ten sam bot nie uruchomi się dwa razy naraz (drugi egzemplarz zgłasza „zajęty”).
- Boty w jednym procesie dzielą limiter zapytań (8 na sekundę) i cache odpowiedzi, więc te same świece są pobierane raz.
- Konto papierowe każdego bota jest osobne; boty nie wpływają na siebie nawzajem.
- Nowy wariant = nowy plik JSON (np. inny stop, trailing, TP1) bez zmian w kodzie. Nowa giełda = nowa klasa w `nlbot/exchanges.py` i wpis w `REGISTRY`.

Pola konfiguracji (domyślne w `nlbot/engine.py`): `entry_offset_h`, `stop`, `tp1`, `f1`, `tp2`, `after` (orig/be/trail), `trail`, `trail_start`, `hold_days`, `lev`, `fee`, `slip`, `account_start`, `margin_pct`, `max_open`, `spot_rule` (strict / allow_no_spot_yet / hindsight tylko do replay), `max_entry_lag_min`, `skip_after_min`, `lookback_days`, `log_oi`, `btc_state`, `enabled`.

## Sprawdzenie poprawności
- `check_bot_vs_backtest.py`: silnik bota odtwarza wyniki testu dla wariantów A, H i J na 154 kontraktach z różnicą 0 (`results_bot_check.txt`).
- Test całego toru na żywych danych Bitget z przeszłości (AXISUSDT, 22.10.2026): wejście 4 min po planie, stop po 1,6 doby, funding doliczony.
- Dwa równoległe uruchomienia: drugi egzemplarz każdego bota zgłosił „zajęty”.

## Ograniczenia
- Wynik +17% (wszystkie 154) i +22% (126 kontraktów, które w chwili wejścia mają spot w ±1 dzień) pochodzi z backtestu na danych Bitget i jest niepotwierdzony poza próbą; funding nie jest w tych liczbach. Na jednym kontrakcie (AXISUSDT) funding zjadł około 37% depozytu w 1,6 doby.
- Open interest z Bitget to tylko bieżący snapshot, historii nie ma; dlatego log do przodu.
- Adapter BingX to szkielet: API sprawdzone (daty startu `launchTime`, świece 1H od startu, funding), ale klasa jeszcze niezaimplementowana (`bots/bingx_short_a.json` jest wyłączony).
- Wejście spóźnione i przesunięcie ceny przy małej płynności nie są modelowane poza stałym poślizgiem 0,3% na stronę.
- Nie jest to rada finansowa.
