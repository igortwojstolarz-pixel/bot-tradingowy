# swingbot (papier, BTC)

Bot wejść według zasad użytkownika (strefy swingu z absorpcją ≥700 BTC) z wyzwalaczem CHoCH na M15, filtrem trendu EMA50 H4 i potwierdzeniem (wolumen ≥2× MA20 albo świeca impulsowa). Silnik daje te same wyzwolenia i te same wyniki co badania (Wynik 8, 9 i 12 w `claude/skaner-swing-poi-strategia.md`).

Tylko papier, publiczne dane Bitget, brak kluczy. Wiele botów w jednym procesie dzieli dane (`Hub`), każdy ma własny katalog, stan i blokadę, tak jak w `nlbot`.

    cd docs/narzedzia
    python3 run_swingbot.py --configs swingbot/configs --out out_swingbot --once
    python3 run_swingbot.py --configs swingbot/configs --out out_swingbot --loop 300
    python3 run_swingbot.py --configs swingbot/configs --out out_swingbot --status
    python3 swingbot/sim_live.py --start 2026-01-23T12:00 --end 2026-02-04T00:00 --out /tmp/sim --fresh

| plik | rola |
|---|---|
| `engine.py` | czysta logika: strefy, wyzwalacze, ocena A/B/C, wielkość pozycji i dźwignia, prowadzenie pozycji, wynik w R |
| `data.py` | świece i transakcje z Bitget, absorpcja w strefie, opcjonalnie pliki godzinowe CryptoHFTData (szybki zimny start) |
| `odbicia.py` | tryb „odbicia” (bot `btc_odbicia`): każde dotknięcie strefy jako osobna papierowa transakcja, zestawienie wg numeru dotknięcia |
| `runner.py` | `Hub` (wspólne dane) i `Bot` (stan, wejścia, prowadzenie, polecenia nadzorcy, dane doradcze) |
| `postmortem.py` | cechy wejścia, MAE/MFE, przyczyna wyniku, zestawienia |
| `sim_live.py` | test całego toru na wybranym fragmencie historii |
| `panel_data.py` | buduje `panel.json` (konto, pozycja, zdarzenia, transakcje, dane doradcze) dla strony podglądu |
| `gh_run.sh` | pętla dla GitHub Actions: krok co 2 minuty (co minutę, gdy któryś bot ma otwartą pozycję) przez ok. 19 minut, zapis stanu do gałęzi `swingbot-data` |
| `check_equivalence.py`, `replay.py` | zgodność silnika z badaniami i odtworzenie historii |
| `check_m1.py` | porównanie prowadzenia pozycji po świecach M1 i M15 na losowych pozycjach z ostatnich dni (publiczne dane Bitget) |
| `SUPERVISOR.md`, `commands/` | procedura nadzorcy i polecenia; na GitHubie polecenia leżą w `commands/<bot>.json` (gałąź `feat/skaner-patternow`) i są kopiowane do botów co krok |
| `configs/*.json` | warianty: `btc_choch_a` (stały cel 4R), `btc_choch_b` (TP1 2R + 7R), `btc_choch_b2` (jak b, ze stopem za swingiem H1 po TP1), `btc_choch_c` (TP1 1R 50% + trailing za swingiem H1, cel 20R), `btc_touch_e` (zwykły bot jak a, wejście na pierwszym dotknięciu strefy; patrz niżej), `btc_odbicia` (pomiar siły odbić: każde dotknięcie strefy, cele 1R, 2R, 3R; osobny bot bez pozycji), `btc_choch_d` (od strefy do strefy: cel = krawędź najbliższej przeciwnej strefy z chwili wejścia, wejście tylko przy co najmniej 2R do niej i nie dalej niż 10R) |

Pierwsze uruchomienie liczy absorpcję dla stref z okna (`zone_life_days`) i do tego czasu nie wchodzi w pozycje (`require_warm`). Wyzwolenia sprzed pierwszego przebiegu są traktowane jako historia. Spóźnione sygnały (powyżej `max_entry_lag_min`) są pomijane i zapisywane jako „przegapione”.

Wyniki botów nie są dowodem skuteczności: wszystkie liczby w badaniach pochodzą z jednej próby BTC (27.12.2025–11.12.2026), z wyborem wariantów po obejrzeniu danych. Dopiero wynik w przód (bez zmian zasad) coś rozstrzyga.

## Wariant d: od strefy do strefy
- Cel ustalany raz, przy wejściu: krawędź najbliższej przeciwnej strefy (dla longa dół strefy podaży nad ceną, dla shorta góra strefy popytu pod ceną), stop jak w pozostałych wariantach, bez trailingu i bez TP1. Konfiguracja: `target: "zone"`, `min_room_r` (domyślnie 2). Gdy strefy docelowej nie ma w zasięgu 10R albo jest bliżej niż `min_room_r`, bot pomija wejście (zdarzenie `pominięte_miejsce`). Ocena A/B/C liczy +1 pkt, gdy cel jest w zasięgu co najmniej 3R.
- Odtworzenie historii (`replay.py`, te same wyzwolenia, trend H4, koszty 0,18%): min 2R N 10, +0,55R netto (I połowa N 5 +1,63R, II połowa N 5 −0,53R); min 3R N 5, +1,06R; min 1,5R N 18, +0,38R (II połowa +0,10R); min 2R z TP1 1R i trailingiem N 11, +0,49R. To około jedno wejście na miesiąc, więc próba jest za mała na jakikolwiek wniosek (t ≤ +1,3). Wariant jest dodany, żeby zebrać dane w przód.

## Wariant e: zwykły bot z wejściem na pierwszym dotknięciu (od 15.12.2026, epoka 2)
- `btc_touch_e` (`entry: "touch"`, `touch.py`) działa jak a/b/b2/c/d: jedna pozycja naraz, ocena A/B/C i ryzyko 10/15/20% konta, stały cel 4R, stop za dalszym brzegiem strefy albo skrajnością świecy dotykającej + 0,1%, prowadzenie po świecach M1. Różnice: wejście na PIERWSZYM dotknięciu ważnej strefy H1/H4 (long z popytu, short z podaży), bez CHoCH i bez potwierdzenia, na otwarciu następnej świecy M15, oraz brak filtra trendu EMA50 H4 (`trend: false`, decyzja użytkownika 15.12.2026). Konto 1000 USDT. Nad pozycją czuwa nadzorca (`SUPERVISOR.md`).
- Epoka: klucz `epoch` w configu (domyślnie 1). Przy zmianie na wyższą bot (gdy nie ma otwartej pozycji) zeruje konto do `account_start`, a pliki wyników poprzedniej epoki zostają jako `*_epoka1.*` (np. `trades_epoka1.csv`); w dzienniku zdarzenie `reset_konta`. Stare wejścia bota e (cel w przeciwnej strefie, bez trendu) i konto 1477,81 USDT po dwóch transakcjach są w tych plikach.
- Odtworzenie historii (`replay.py`, te same strefy, jedna pozycja, koszty 0,18%): konfiguracja e bez trendu i ze stałym celem 4R (wariant Z4) N 257, trafienie 18%, brutto −0,13R, netto −0,41R (t −3,5; I połowa −0,28R, II połowa −0,61R). Bez trendu cel 2R N 365, netto −0,30R; cel 3R N 283, −0,41R. Dla porównania z trendem H4 i celem 4R N 156, netto −0,21R (t −1,3). Wejście na dotknięciu samo nie ma przewagi, a bez filtra trendu jest gorsze, więc to test, czy nadzorca ją dodaje. Pierwsze dotknięcie w tych danych wypada w 90% w pierwszej świecy M15 po powstaniu strefy.
- Zasada „pierwsze dotknięcie”: strefa jest brana tylko raz (kolejne dotknięcia mierzy `btc_odbicia`). Bez filtra trendu pierwsze dotknięcie nie jest już odrzucane z powodu trendu H4 (13.12 tak odpadł long z 47 371–47 603).

## Pomiar siły odbić (`btc_odbicia`, każde dotknięcie strefy)
- `btc_odbicia`: `tryb: "odbicia"` (`odbicia.py`, wyzwolenia z `touch.py` z `every=True`). Każde dotknięcie ważnej strefy H1/H4 to osobna papierowa transakcja, wiele naraz, bez filtra trendu. Konto papierowe (pomiar na żywo liczony od 14.12.2026 20:18 UTC, `od_ms`; do 15.12 był to tryb bota e): 1000 USDT, `ryzyko_pct` 0,005 (0,5% konta na dotknięcie), tylko dotknięcia `na_zywo`, wynik księgowany przy zamknięciu; na oknie 14.10-13.12 bywało 45 otwartych naraz, przy 1% depozyt przekraczał konto. Nowe dotknięcie = świeca M15 sięga strefy, a poprzednia była w całości poza nią. Wejście na otwarciu następnej świecy M15 (do 15 minut po dotknięciu), stop za dalszym brzegiem strefy albo skrajnością świecy dotykającej + 0,1%, ryzyko 0,3-5% ceny (inne dotknięcia odpadają). Trzy równe części z celami 1R, 2R, 3R, stop się nie rusza, limit 240 h; przy stopie i celu w jednej świecy liczy się stop. Liczone ze świec M15, więc przerwy w działaniu niczego nie gubią.
- Wyniki: `<bot>/odbicia.csv` (numer dotknięcia, trafione cele, MFE, R brutto i netto po 0,18%, `na_zywo` = dotknięcie po uruchomieniu trybu) i tabela na panelu wg numeru dotknięcia.
- Pierwsze wyliczenie z okna 14.10-13.12.2026 (N 377 zamkniętych): 1R 56%, 2R 35%, 3R 21% przy ok. 50/33/25% dla czystego przypadku; średnio -0,18R netto (brutto ok. 0). Jedno okno ok. 60 dni, to nie dowód.

## Wersja scalpingowa M15/M5 (badanie, bez bota na żywo)
- Kod: `scalp.py` (strefy z M15: fraktal z wolumenem RV >= 2, bez absorpcji, bo transakcji z kwadransów nie ma dla całego roku; wyzwolenie CHoCH na M5 przez ten sam `engine.triggers` z parametrem `step`) i `replay_scalp.py` (ocena każdego wyzwolenia osobno + losowa kontrola o tym samym kierunku i ryzyku). Wynik: `result_swingbot_scalp.txt`.
- BTC, 20.12.2025-11.12.2026: 640 wejść (ok. 55 miesięcznie), mediana ryzyka 0,49% ceny, więc koszt 0,18% to 0,36R na transakcję. Jakość wejść: trafienie celu 2R 18,9% przy 21,1% w losowej kontroli, brutto -0,05R (kontrola +0,01R). Z trendem H4 (N 296) brutto -0,03R wobec +0,03R. Netto po kosztach we wszystkich 12 ustawieniach -0,21...-0,36R. Wejścia nie są lepsze od losowych, a koszty zjadają ok. 0,3R na transakcję.
- Odniesienie na tej samej mierze: wejścia swingowe (strefy H1/H4 z absorpcją, CHoCH M15) wszystkie N 560 brutto +0,07R przy celu 2R (kontrola +0,02R); z trendem H4 N 147 brutto +0,27R wobec +0,03R kontroli, netto po 0,18% +0,07R przy 2R (to dane, z których wybrano reguły, więc wynik zawyżony).
- Nie sprawdzono: wyzwalacz M1 (dane minutowe pobrane tylko częściowo), strefy M15 z absorpcją z transakcji.

## Prowadzenie pozycji na świecach M1
- Wejścia (strefa, CHoCH, potwierdzenie, cena otwarcia następnej świecy M15) zostają na M15, tak jak w badaniach. Otwartą pozycję bot prowadzi po zamkniętych świecach minutowych (`manage_tf: "1m"` w konfiguracji; domyślnie `m15`). Stop, TP1, TP2 i przesunięcie stopu za swingiem H1 zapisują się więc w dzienniku w ciągu minuty, a nie po zamknięciu świecy M15. Świece M1 są dociągane z API tylko przy otwartej pozycji (kilka sztuk na krok, bez zapisu na dysk).
- Długość świecy jest ustalana raz na pozycję (`tf_ms`), więc zmiana `manage_tf` nie zadziała na pozycję już otwartą.
- Ta sama reguła remisu: gdy w jednej świecy padły stop i cel, liczy się stop. Na M1 zdarza się to znacznie rzadziej niż na M15, więc wyniki z M1 są minimalnie lepsze niż w badaniach (zachowawcze założenie M15 znika). W teście `check_m1.py` (400 losowych pozycji z 6 dni, 4 warianty) 99% pozycji kończy się identycznie, a różnice to świece z remisem stop/cel, w których M1 pokazuje TP1 przed stopem (średnia R o 0,004–0,012 wyższa). To nie jest przewaga strategii, tylko mniejsza pesymistyczna korekta symulacji.
- Przy awarii pobierania M1 krok jest pomijany (zdarzenie `m1_błąd`), a brakujące świece są doganiane w następnym kroku; pozycja nie przechodzi na M15.

## Hosting na GitHubie i panel
- Workflow `.github/workflows/swingbot.yml` uruchamia `gh_run.sh` co 20 minut (jedno zadanie naraz, następne rusza po poprzednim). W środku bot sprawdza rynek co 2 minuty, a przy otwartej pozycji co minutę. Nie używa żadnych sekretów, kluczy ani zleceń, tylko publicznych danych Bitget i tokenu repozytorium do zapisu gałęzi danych.
- Stan, dziennik i `panel.json` trafiają do gałęzi `swingbot-data` jako jeden, za każdym razem nadpisywany commit (historia repozytorium nie rośnie; pełna historia transakcji jest w `trades.csv`). Repozytorium jest publiczne, więc te dane (papierowe konto i transakcje) też są publiczne.
- Panel (tylko podgląd, nic nie wysyła): `docs/swingbot/index.html`, adres po włączeniu GitHub Pages: `https://igortwojstolarz-pixel.github.io/bot-tradingowy/swingbot/`. Czyta `panel.json` z gałęzi danych, odświeża się co minutę, pokazuje pozycję i wykres (strefy popytu i podaży jako pasy, poziomy wejścia, stopu i celów), konto, zdarzenia, transakcje, przyczyny strat i dane doradcze. Test lokalny: `index.html?data=<adres lub plik panel.json>`.
- Włączenie (czynności właściciela repo): scalić PR do `main`; Settings → Pages → źródło „Deploy from branch”, `main`, folder `/docs`; Actions → swingbot → Run workflow (pierwszy przebieg liczy absorpcję dla stref z 60 dni, ok. 10 minut, panel pokazuje „rozgrzewka”). Harmonogram działa dopiero po scaleniu do `main`. Wyłączenie: Actions → swingbot → menu (…) → Disable workflow.
- Ograniczenia: harmonogram GitHuba nie jest punktualny, a między zadaniami bywają przerwy; sygnał wykryty po więcej niż 10 minutach od otwarcia świecy jest pomijany jako „przegapione”. Przy braku aktywności w repozytorium przez 60 dni GitHub sam wyłącza harmonogram. Adresy IP GitHuba mogą być blokowane przez giełdę; pierwszy przebieg to pokaże (panel pokaże „brak danych” albo błędy w zdarzeniach).
