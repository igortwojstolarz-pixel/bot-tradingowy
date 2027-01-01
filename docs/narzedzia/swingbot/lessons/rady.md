# Rady nadzorcy swingbota (tryb nauczyciela)

Każda rada to hipoteza do testu, nie zmiana zasad. O zmianie zasad decyduje użytkownik.

## 2026-12-13 (niedziela): przegląd tygodniowy, stan na 19:01 UTC

**Co się stało** (boty działają od 11.12)
- Zamkniętych transakcji: 0. Nie ma jeszcze wyników ani post mortem.
- Jedno wejście, wspólne dla a, b, b2 i c: short 13.12 o 07:00 po 48 295,4, stop 48 696,85 (1R = 0,83% ceny), ocena C, przy strefie oporu 48 412–48 720.
- Przebieg: najpierw cena podeszła blisko stopu (MAE 0,93R), potem spadła do 47 406 (MFE 2,22R), o 19:01 jest na 47 960.

| bot | co zrobił | wynik teraz (brutto, pozycja otwarta) | gdyby trafił obecny stop |
|---|---|---|---|
| a | pełna pozycja, cel 4R | ok. +0,84R | −1,00R |
| b | TP1 na 2R o 16:40, stop bez zmian | ok. +1,42R | +0,50R |
| b2 | TP1 na 2R, stop za swingiem H1 (48 322) | ok. +1,42R | ok. +0,97R |
| c | TP1 na 1R o 10:25, stop 48 322 od 16:00 | ok. +0,92R | ok. +0,47R |
| d | pominął: do przeciwnej strefy tylko 1,7R (minimum 2R) | 0 | – |
| e | brak wejść od startu 13.12 07:35 | 0 | – |

Koszt całej transakcji (0,18%) to tu ok. 0,22R do odjęcia.

**Czego to uczy** (na razie tylko opis, jedna transakcja)
- Stop za knotem z zapasem wytrzymał: cena przeszła 93% drogi do stopu i zawróciła.
- Stop przesunięty za swing H1 z buforem 0,5% wylądował prawie na wejściu (48 322 przy wejściu 48 295).
- Dane doradcze: delta przeciw pozycji przez 5 świec M15 z rzędu (16:45–17:45), cena odbiła z 47 642 do 47 986, ale świeca H1 18:00 zamknęła się poniżej ostatniego szczytu 48 082 (bez CHoCH). Sprawdzić po zamknięciu pozycji, czy ostrzeżenie miało rację.

**Co można sprawdzić (jedna hipoteza)**
- Hipoteza: po TP1 bufor 1,0% za swingiem H1 (zamiast 0,5%) da lepszy łączny wynik netto w R w wariantach b2 i c.
- Uzasadnienie: przy 0,5% reszta pozycji ma mało miejsca. W odtworzeniu historii b (stop bez zmian) miał +0,51R netto na transakcję przy N 55, a b2 (trailing 0,5%) +0,33R przy N 80, czyli łącznie ok. +28R i +26R. Różnica łączna jest mała, więc nie wiadomo, czy trailing szkodzi. Procedura dopuszcza bufor 0,5–1,5%.
- Jak sprawdzić: `replay.py` na 560 wyzwoleniach, `trail_buf` 0,005 / 0,010 / 0,015 dla b2 i c, koszty 0,18%, osobno obie połowy roku; porównać sumę R i średnią. Brać pod uwagę tylko, jeśli lepiej w obu połowach.

**Pewność:** N = 0 zamkniętych transakcji (N < 20). Z tego tygodnia nie wynika nic o skuteczności żadnego wariantu.

## 2026-12-14: pierwsza zamknięta transakcja (short 13.12 07:00 → 14.12 03:02 UTC, wspólna dla a, b, b2, c)

**Co się stało**
- Cena doszła do oporu 48 412–48 720. Boty weszły w short po 48 295, stop 48 697 (1R = 401 USD = 0,83%), ocena C.
- Najpierw poszła 0,93R przeciw (prawie stop), potem spadła do 47 107 (+2,96R).
- Świeca H1 01:00 zamknęła się na 47 136, pod wszystkimi dołkami H1 od 12.12 02:00 (najniższy 47 333). Świeca H1 02:00 wróciła do środka (47 664). To „nieudane wybicie” z procedury Węża, więc nadzorca zamknął cztery pozycje po 47 641.

| bot | prowadzenie | wynik netto |
|---|---|---|
| a | cel 4R, bez TP1 | +1,41R (+141 USDT) |
| b | TP1 na 2R, reszta do 7R | +1,60R (+160 USDT) |
| b2 | jak b, stop za swingiem H1 | +1,60R (+160 USDT) |
| c | TP1 na 1R, trailing | +1,10R (+110 USDT) |
| d | pominął (do przeciwnej strefy ok. 47 600 tylko 1,7R) | 0 |
| e | nie brał udziału | – |

**Czego to uczy** (jedna transakcja, to tylko opis)
- TP1 na 2R dał najwięcej. TP1 na 1R (c) wziął za mało z ruchu do 3R.
- d pominął wejście, które w innych wariantach zarobiło.
- Odpowiedź na pytanie z niedzieli: ostrzeżenie z delty (13.12 16:45–17:45) było fałszywe, potem przyszedł nowy dołek. OI i funding były płaskie.
- Sprostowanie do wpisu z niedzieli: stop nie stał za najwyższym knotem (48 720), tylko 0,1% nad niższym szczytem 48 648. Tak działa bot; Wąż v2.0 wymaga 0,5–1,5% za najwyższym knotem.

**Co można sprawdzić (jedna hipoteza)**
- Hipoteza: mechaniczne wyjście po nieudanym wybiciu H1 poprawia wynik netto.
- Definicja do testu (ustalona przed testem): po wejściu świeca H1 zamyka się po stronie zysku poza skrajnością 24 poprzednich świec H1, a w ciągu 1–3 następnych świec zamyka się z powrotem → wyjście na zamknięciu.
- Uzasadnienie: procedura v2.0 to przewiduje, a boty same tego nie robią.
- Jak sprawdzić: `replay.py` na 560 wyzwoleniach CHoCH (warianty a, b, b2, c) i 751 dotknięciach, z wyjściem i bez, koszty 0,18%, osobno obie połowy roku. Brać pod uwagę tylko, jeśli lepiej w obu.

**Do sprawdzenia w niedzielę 20.12: co by było bez interwencji**
- Od 14.12 03:02 przez 48 h: co padło pierwsze, stop (a, b: 48 697; b2, c: 48 258, dalej przesuwany za swingami H1) czy cel (a: 46 690; b, b2: 45 485; c: 40 266).
- Wynik netto przy stopie: a −1,22R, b +0,28R, b2 +0,83R, c +0,33R. Przy celu: a +3,78R, b i b2 +4,28R.

**Pewność:** N = 1 (cztery boty to to samo wejście), N < 20. Nic to nie mówi o skuteczności.

## 2026-12-14: bot e, long od dotknięcia strefy (09:15 → 11:43 UTC)

**Co się stało**
- Świeca H1 08:00 mocno spadła (47 321 → 47 027, dołek 46 840, wolumen 2,26× średniej z 20 świec). Jej dolny knot stał się strefą wsparcia 46 840–47 027.
- Cena była w niej od razu, więc o 09:15 bot kupił po 46 980. Stop 46 737,6 (0,52% od wejścia), cel 48 412 (5,9R), ocena B.
- Cena dała najwyżej +0,36R. O 09:30 podeszła pod stop (0,93R), potem stała w miejscu, a o 11:43 knot zebrał stop (później dołek 46 636).
- Wynik: −1,00R brutto, −1,35R netto (−202 USDT, konto 1000 → 798).

**Czego to uczy** (jedna transakcja, to tylko opis)
- Przy ciasnym stopie koszty są duże (0,35R). Zamiast planowanych 150 USDT (ocena B) strata to 202 USDT, czyli 20,2% konta.
- Strefa miała 0 godzin: „pierwsze dotknięcie” było tu wejściem w trwający spadek, przeciw trendowi H4.
- Świeca H1 09:00 zamknęła się na 46 839,1, czyli 1,2 USD pod strefą. To formalnie „zamknięcie H1 za strefą”, ale na styk, a następna świeca wróciła do strefy. Nadzorca nie zamknął. Wyjście tam dałoby ok. −0,93R netto.
- Dane doradcze nie ostrzegły przed stopem.

**Co można sprawdzić (jedna hipoteza)**
- Hipoteza: przy wejściu od dotknięcia bufor stopu 0,5% (zamiast 0,1%) daje lepszą sumę R netto.
- Uzasadnienie: Wąż v2.0 wymaga 0,5–1,5% bufora. Tu stop byłby na 46 550 i knot do 46 636 by go nie trafił (nie wiadomo, co dalej), koszt spadłby do ok. 0,2R, a cel byłby 3,3R.
- Jak sprawdzić: replay na 751 dotknięciach, bufor 0,1 / 0,5 / 1,0%, cel w przeciwnej strefie (min. 2R), koszty 0,18%, osobno obie połowy roku. Brać pod uwagę tylko, jeśli lepiej w obu.
- W niedzielę 20.12 sprawdzić: co od 14.12 11:43 przez 48 h padło pierwsze, 46 550 czy 48 412.

**Pewność:** N = 1 dla bota e, N < 20. Nic to nie mówi o skuteczności.

## 2026-12-14: bot e, short od dotknięcia strefy (16:15 → 22:34 UTC)

**Co się stało**
- Świeca H1 15:00 wyskoczyła do 47 277,6 i oddała większość ruchu (zamknięcie 46 976, wolumen 2,28× średniej z 20 świec). Jej górny knot stał się strefą oporu 46 976–47 278.
- O 16:15 cena wróciła do strefy i bot sprzedał po 47 126. Stop 47 324,9 (0,42%), cel 45 910,7 (góra strefy wsparcia poniżej), ocena B.
- Cena poszła najwyżej 0,60R przeciw. O 17:00 było już +3,4R, potem odbicie do ok. +1,3R (20:00) i dalszy spadek. Cel trafiony o 22:34.
- Wynik: +6,11R brutto, +5,68R netto (+680 USDT, konto 798 → 1478). Nadzorca nie ingerował.

**Czego to uczy** (jedna transakcja, to tylko opis)
- Dwie transakcje e z 14.12 miały świeżą strefę, pierwsze dotknięcie i stop 0,1% za knotem. Long przeciw trendowi H4: −1,35R. Short zgodnie z trendem: +5,68R.
- Zostawienie pozycji w spokoju się opłaciło: odbicie oddało ponad 2R z zysku na papierze, a cel i tak padł.
- Seria 4 świec z deltą przeciw pozycji (18:00–18:45) była fałszywym alarmem.
- Sprawdzenie rannej hipotezy o szerszym stopie dla longa: tu by nie pomógł. 46 550 padło (16:45, świeca M15) przed celem 48 412. To jeden przypadek, hipoteza zostaje do testu.

**Co można sprawdzić (jedna hipoteza)**
- Hipoteza: dla wejść od dotknięcia filtr zgodności z trendem H4 (EMA50) poprawia wynik netto w R.
- Uzasadnienie: Wąż v2.0 każe grać zgodnie ze strukturą H4; bot e celowo tego nie filtruje.
- Jak sprawdzić: replay na 751 dotknięciach, osobno zgodne i przeciwne trendowi, ten sam stop i cel, koszty 0,18%, obie połowy roku. Porównać sumę i średnią R netto. Brać pod uwagę tylko, jeśli lepiej w obu połowach.

**Przy okazji: nasze zamknięcie shorta z 13.12** (pełny bilans w niedzielę 20.12)
- Bez interwencji a trafiłby cel 46 689,6 o 11:30 (stop 48 697 nie był zagrożony): +3,78R netto zamiast +1,41R.
- b i b2 miały cel 45 485; do 22:54 dołek to 45 500, więc jeszcze nierozstrzygnięte.
- To jeden przypadek, nie wniosek przeciw regule „nieudane wybicie”.

**Pewność:** N = 2 dla bota e, N < 20. Nic to nie mówi o skuteczności.

## 2026-12-16: bot e, long od dotknięcia strefy (15:15 → 15:26 UTC; wpis dopisany 17.12)

**Co się stało**
- Świeca H1 14:00 spadła (43 779 → 43 425, dołek 43 233, duży wolumen). Jej dolny knot od razu stał się strefą wsparcia 43 233–43 425.
- Cena była już w strefie, więc o 15:15 bot kupił po 43 313. Stop 43 057 (0,59%), cel 44 334 (4R), ocena B.
- Po 11 minutach stop (wykonany po 43 036), bez żadnego ruchu w naszą stronę (MFE 0,03R). Do wieczora cena zeszła do 42 482.
- Wynik: −1,09R brutto, −1,39R netto (−209 USDT, konto 1000 → 792). Nadzorca nie ingerował.

**Czego to uczy** (jedna transakcja, to tylko opis)
- Układ jak w longu z 14.12 09:15 (poprzednia epoka, −1,35R): strefa miała 0 godzin, kupno w trwający spadek, przeciw trendowi H4. Strefa, która właśnie powstała ze spadkowej świecy, nie pokazała jeszcze, że kogokolwiek zatrzymuje.
- Przy ciasnym stopie koszty zjadają ok. 0,3R, więc strata jest wyraźnie większa niż planowane 150 USDT.

**Co można sprawdzić (jedna hipoteza)**
- Hipoteza: dla wejść od dotknięcia wymóg, żeby strefa miała co najmniej 1 pełną godzinę, poprawia wynik netto w R.
- Uzasadnienie: odcina wejścia w tę samą falę, która strefę utworzyła.
- Jak sprawdzić: replay na 751 dotknięciach, podział na wiek strefy < 1 h i ≥ 1 h, ten sam stop i cel 4R, koszty 0,18%, osobno obie połowy roku. Brać pod uwagę tylko, jeśli lepiej w obu.

**Pewność:** N = 1 w epoce 2 bota e, N < 20. Nic to nie mówi o skuteczności.

## 2026-12-17: short 15.12 22:45, wspólny dla a, b, b2, c

**Co się stało**
- Cena odbiła się od oporu H4 45 321–46 157. Boty weszły w short po 44 896, stop 45 896 (1R = 1000 USD = 2,23%), ocena B.
- Spadła do 42 482 (+2,41R) 16.12 wieczorem, potem mocno odbiła. Świeca H1 17.12 01:00 zamknęła się na 45 026, nad ostatnim niższym szczytem 44 422. To CHoCH H1 przeciw shortowi.
- b2 i c miały już stop przesunięty nad ten szczyt i wyszły same o 01:02. a i b siedziały dalej; nadzorca zamknął je o 10:54 po 45 403,5.

| bot | prowadzenie | wyjście | wynik netto |
|---|---|---|---|
| a | cel 4R, bez TP1 | nadzorca 10:54, CHoCH H1 | −0,58R (−100 USDT) |
| b | TP1 na 2R, reszta do 7R | nadzorca 10:54, CHoCH H1 | +0,67R (+117 USDT) |
| b2 | TP1 na 2R, stop za szczytem H1 | stop 44 644 o 01:02 | +1,05R (+183 USDT) |
| c | TP1 na 1R, stop za szczytem H1 | stop 44 644 o 01:02 | +0,55R (+91 USDT) |
| d | pominął (do przeciwnej strefy tylko 0,2R) | – | 0 |

**Czego to uczy** (jedno wejście, to tylko opis)
- +2,41R na ekranie to jeszcze nie zysk. a nic nie zabezpieczył i skończył na minusie.
- TP1 na 2R ze stopem za szczytem H1 (b2) wypadł najlepiej. TP1 na 1R (c) wziął połowę z tego.
- Nadzorca zareagował ok. 9 godzin po świecy z CHoCH. Wyjście od razu (ok. 45 026) dałoby ok. −0,20R w a i +0,86R w b.
- Seria 4 świec z deltą przeciw pozycji (16.12 16:30–17:15) przyszła tuż przed dołkiem. Poprzednie takie serie (13.12, 14.12) były fałszywymi alarmami, więc to nadal nie jest reguła.

**Co można sprawdzić (jedna hipoteza)**
- Hipoteza: dla a i b automatyczne wyjście na zamknięciu pierwszej świecy H1 za ostatnim potwierdzonym szczytem (short) albo dołkiem (long) H1 (fraktal w = 2) poprawia wynik netto.
- Uzasadnienie: procedura v2.0 to przewiduje, a dziś zależy to od tego, kiedy zajrzy nadzorca.
- Jak sprawdzić: `replay.py` na 560 wyzwoleniach CHoCH, a i b z regułą i bez, koszty 0,18%, osobno obie połowy roku. Brać pod uwagę tylko, jeśli lepiej w obu.

**Do sprawdzenia w niedzielę 20.12: co by było bez interwencji**
- Od 17.12 10:54 przez 48 h: co padło pierwsze, stop 45 896 czy cel (a: 40 895; b: 37 895).
- Wynik netto przy stopie: a ok. −1,07R, b ok. +0,43R. Przy celu: a ok. +3,93R, b ok. +4,43R.

**Pewność:** N = 2 zamknięte wejścia w a i b, N < 20. Nic to nie mówi o skuteczności.

## 2026-12-17: short 17.12 09:00, wspólny dla b2 i c

**Co się stało**
- Cena ledwo dotknęła tego samego oporu (knot 45 324, trzy dolary w strefie), dała CHoCH M15 w dół z wolumenem 2,24× średniej. b2 i c weszły w short po 44 858, stop 45 370 (1,14%), ocena B.
- Zysk doszedł tylko do +0,14R. O 10:30 duża świeca (2725 BTC) wybiła do 45 675 i o 10:31 padł stop.
- Wynik: b2 −1,16R (−233 USDT, konto 1109), c −1,16R (−209 USDT, konto 993). a i b siedziały jeszcze w poprzednim shorcie, d pominął (brak strefy docelowej).

**Czego to uczy** (jedno wejście, to tylko opis)
- EMA50 H4 mówiła „spadki”, ale struktura H1 od siedmiu godzin mówiła „wzrosty” (CHoCH w świecy 01:00). Bot patrzy tylko na EMA50 H4.
- Stop 45 370 stał tuż nad szczytem z 01:00 (45 368), więc zebrało go pierwsze nowe maksimum.
- Delta była przeciw pozycji w dwóch świecach tuż przed stopem (−29%, −28%). Za mało, żeby na tym coś opierać.

**Co można sprawdzić (jedna hipoteza)**
- Hipoteza: pomijanie wejść CHoCH M15 przeciw ostatniemu przełamaniu struktury H1 (short po wzrostowym CHoCH H1, long po spadkowym) poprawia wynik netto.
- Uzasadnienie: Wąż v2.0 każe nie grać przeciw strukturze wyższego interwału.
- Jak sprawdzić: `replay.py` na 560 wyzwoleniach CHoCH, podział na zgodne i przeciwne ostatniemu zamknięciu H1 za potwierdzonym fraktalem (w = 2), to samo prowadzenie, koszty 0,18%, osobno obie połowy roku. Brać pod uwagę tylko, jeśli lepiej w obu.

**Pewność:** N = 1 (dwa boty to to samo wejście), N < 20. Nic to nie mówi o skuteczności.

## 2026-12-17: bot e, long od dotknięcia strefy (15:30 → 15:37 UTC)

**Co się stało**
- Świeca H1 14:00 mocno skoczyła (dołek 45 130, szczyt 46 246, wolumen 2,45× średniej). Jej dolny knot od razu stał się strefą wsparcia 45 130–45 531.
- Cena zaraz wróciła w dół: świeca M15 15:15 spadła z 45 746 do 45 339 i weszła w strefę. O 15:30 bot kupił po 45 329. Stop 45 085 (0,54%), cel 46 303 (4R), ocena C.
- Zysk doszedł tylko do +0,28R, a po 7 minutach knot do 45 050 zebrał stop. Jeszcze w tej samej świecy M15 cena odbiła do 45 555.
- Wynik: −1,00R brutto, −1,34R netto (−106 USDT, konto 792 → 686). Nadzorca nie ingerował, pozycja otworzyła się i zamknęła między przeglądami.

**Czego to uczy** (jedna transakcja, to tylko opis)
- To znów układ z 14.12 09:15 i 16.12 15:15: long od strefy młodszej niż godzina, przeciw trendowi H4, szybki stop. Trzy takie wejścia to nadal za mało na regułę.
- Kupiliśmy w trakcie mocnego spadku (korpus świecy dotykającej 79% zakresu, zakres 1,9× ATR), bez czekania na żaden znak zatrzymania.
- Przy stopie 0,54% koszty to 0,34R, więc zamiast planowanych 79 USDT strata to 106 USDT (13% konta zamiast 10%).

**Co można sprawdzić (jedna hipoteza)**
- Hipoteza: dla wejść od dotknięcia pomijanie dotknięć silną świecą M15 przeciw pozycji poprawia wynik netto w R.
- Uzasadnienie: taka świeca pokazuje, że strona przeciwna jeszcze nie skończyła. Wąż v2.0 każe najpierw poczekać na CHoCH M15 i potwierdzenie.
- Jak sprawdzić: replay na 751 dotknięciach, próg ustalony przed testem: świeca dotykająca ma `body` ≤ −0,6 i `rngatr` ≥ 1,2 → pomiń. Ten sam stop i cel 4R, koszty 0,18%, osobno obie połowy roku. Brać pod uwagę tylko, jeśli lepiej w obu.

**Pewność:** N = 2 w epoce 2 bota e, N < 20. Nic to nie mówi o skuteczności.

## 2026-12-17: bot e, long od dotknięcia strefy (16:15 → 23:33 UTC)

**Co się stało**
- Świeca H1 15:00 spadła do 45 050 i wróciła. Jej dolny knot od razu stał się strefą popytu (dołek 45 050). Po zamknięciu świecy cena wróciła do strefy.
- O 16:15 bot kupił po 45 508,5. Stop 45 004,95 (1,11%), cel 47 522,7 (4R), ocena C, miejsce do przeciwnej strefy 2,9R.
- Tym razem cena poszła w górę: +1,87R (szczyt 46 474 o 18:15). Potem 5 godzin w poziomie, a od 22:15 w dół. O 23:30 świeca M15 spadła do 44 500 (wolumen 3768 BTC) i o 23:33 zebrała stop.
- Wynik: −1,00R brutto, −1,16R netto (−80 USDT, konto 686 → 606). Nadzorca nie ingerował. Po zamknięciu bot e przeszedł do epoki 3 (góra-dół, konto 1000 USDT).

**Czego to uczy** (jedna transakcja, to tylko opis)
- To pierwsza strata epoki 2, która najpierw była w dużym plusie. Dwie poprzednie kończyły się w 7–11 minut bez ruchu w naszą stronę. Ta miała 7 godzin na wyjście i go nie zrobiła, bo stały cel 4R nie zakłada częściowego zysku, a stop się nie rusza.
- Wszystkie trzy straty epoki 2 to wejścia w strefę o wieku 0–0,25 h (opis, N 3). Próg silnej świecy przeciw pozycji (z wpisu 17.12) spełniła tylko jedna z trzech (dziś świeca dotykająca była spokojna).
- Dane doradcze (delta) od 18:15 w większości przeciw pozycji, ale to dane doradcze, bez testu na historii.

**Co można sprawdzić (jedna hipoteza)**
- Hipoteza: dla wejść od dotknięcia zamknięcie 50% pozycji na 1R (stop reszty bez zmiany) poprawia wynik netto w R względem stałego celu 4R bez częściowego wyjścia.
- Uzasadnienie: procedura Węża v2.0 (pkt 8) każe zamknąć połowę na pierwszym poziomie, a e w epoce 2 tego nie robił. Ta transakcja miała 1,87R w ręku, a skończyła na −1R.
- Jak sprawdzić: `replay.py` na 751 dotknięciach, warianty: cel 4R bez TP1 (B01) i TP1 1R 50% + cel 4R, ten sam stop, koszty 0,18%, osobno obie połowy roku. Brać pod uwagę tylko, jeśli lepiej w obu. Przy okazji sprawdzić ten sam dodatek do trybu góra-dół (F10).

**Pewność:** N = 3 w epoce 2 bota e (wszystkie straty), w epoce 3 N = 0, N < 20. Nic to nie mówi o skuteczności.

## 2026-12-20: long 19.12 21:15, wspólny dla a, b, b2, c, d (stop 02:49 UTC)

**Co się stało**
- Świeca H1 17:00 zrobiła sweep w dół (dołek 46 554, zamknięcie 46 823, wolumen 2,22× średniej z 20 świec). Jej dolny knot stał się strefą popytu 46 554–46 823.
- Trzy godziny później, o 21:15, po CHoCH M15 (wolumen 2,17× średniej) pięć botów kupiło po 47 193,1. Stop 46 619,33 (1R = 573,8 USD = 1,22%), ocena B (a, b, b2, c) albo C (d), cel a 49 488, d 48 412.
- Cena doszła najwyżej do +0,18R (ok. 47 296). Potem zsuwała się: 00:00 H1 zeszło do 46 781 (MAE 0,72R), 02:15 M15 do 46 659 (0,93R). O 02:49 knot sięgnął stopu (ok. 46 595 według MAE bota e) i cena wróciła na ok. 46 706. Dalszy brzeg strefy (46 554) się utrzymał.
- Wynik: −1,00R brutto, −1,16R netto we wszystkich pięciu. Nadzorca nie ingerował (nie było czego: CHoCH H1 przeciw pozycji ani nieudanego wybicia).

| bot | prowadzenie | wynik netto | USDT | konto | suma R netto od startu (opis) |
|---|---|---|---|---|---|
| a | cel 4R, bez TP1 | −1,16R | −180,68 | 861,05 | −0,33R (N 3) |
| b | TP1 2R, reszta do 7R | −1,16R | −221,44 | 1055,29 | +1,11R (N 3) |
| b2 | jak b, stop za swingiem H1 po TP1 | −1,16R | −192,38 | 916,80 | +0,33R (N 4) |
| c | TP1 1R + trailing | −1,16R | −172,15 | 820,42 | −0,67R (N 4) |
| d | cel w przeciwnej strefie | −1,16R | −115,63 | 884,37 | −1,16R (N 1) |

**Czego to uczy** (jedno wspólne wejście, to tylko opis)
- Przy MFE 0,18R żaden TP1 nie był w zasięgu (1R, 2R), więc wszystkie warianty prowadzenia wyszły tak samo. Różnica w USDT to tylko ocena (d: C, 10% konta) i saldo.
- Stop stał 0,1% pod dołkiem od dotknięcia (46 666, świeca H1 18:00), czyli w środku strefy, 65 USD nad jej dolnym brzegiem. Knot ok. 25 USD pod stopem go zebrał, strefa jako całość wytrzymała. Wąż v2.0 (pkt 7) liczy stop od najniższego knota (46 554) z buforem 0,5–1,5%, czyli ok. 46 321–45 856 (1,85–2,83% od wejścia). Przy takim stopie MAE byłoby ok. 0,45–0,69R, a pozycja jeszcze by żyła; dalszy los nieznany. Przy większej odległości stopu mniejsza pozycja i dźwignia (a nie większa strata).
- To druga strata z pełnym stopem 0,1% za swingiem po 17.12 10:31 (b2, c). Wtedy wybicie poszło 0,7% za stop, dziś tylko 0,05%.
- Dane doradcze: delta przeciw pozycji w ostatnich 5 kwadransach z rzędu przed stopem, OI rosło przy spadku ceny (+221 BTC), funding +0,01%. Po fakcie trafne, ale serie 4–5 kwadransów z 13.12 i 14.12 były fałszywym alarmem, a reguła nie ma testu na historii.
- Opis bota e (epoka 3, nie jest nadzorowany): od 19.12 18:16 trzyma long po 46 703,4 ze stopem 46 088,46 (dalszy brzeg strefy −1%). Ten sam knot go nie ruszył (MAE 0,18R), cena jest przy wejściu. Wejścia są inne (pierwsze dotknięcie vs CHoCH po 3 h), więc to nie porównanie wariantów.

**Co można sprawdzić (jedna hipoteza, zapisana przed testem)**
- Hipoteza: dla botów z wejściem CHoCH stop za dalszym brzegiem strefy (z knotem sweep) z buforem 0,5 / 1,0 / 1,5% daje lepszą średnią R netto niż stop 0,1% pod dołkiem od dotknięcia.
- Uzasadnienie: Wąż v2.0 pkt 7 (stop za ostatnim wyraźnym dołkiem/szczytem + 0,5–1,5%, nigdy tuż pod poziomem). Dwie ostatnie straty ze stopem początkowym (17.12 10:31 b2/c i dziś pięć botów) miały stop 0,1% za swingiem, w obrębie strefy.
- Jak sprawdzić: `replay.py` na 560 wyzwoleniach CHoCH (warianty a i b2), stop obecny vs trzy bufory za dalszym brzegiem strefy, dwa warianty celu (4R liczone od nowego stopu oraz ta sama cena celu co dziś), koszty 0,18% (przy szerszym stopie koszt w R jest mniejszy), wejścia z nowym stopem ponad limit ryzyka bota policzyć osobno, osobno obie połowy roku. Brać pod uwagę tylko, jeśli lepiej w obu połowach. Zbiega się z testem B01–B15 dla e (bufor 0,1–1,5%), ale tam chodzi o 751 dotknięć, a tu o 560 wyzwoleń CHoCH.

**Pewność:** N = 1 wspólne wejście (pięć botów to to samo), N < 20. Nic to nie mówi o skuteczności żadnego wariantu ani o buforze stopu.

## 2026-12-20: long 20.12 06:15, wspólny dla a, b, b2, c, d (stop 14:01 UTC, zrzut M15)

**Co się stało**
- Świeca H1 03:00 zeszła do 46 120,1 i zamknęła się na 46 482,5. Jej dolny knot stał się strefą popytu 46 120,1–46 482,5 (absorpcja 1627 BTC). Po dwóch godzinach (8 świec M15) przyszedł CHoCH M15 z silną świecą (wolumen 1,82× średniej z 20 świec).
- O 06:15 pięć botów kupiło po 46 594,0. Stop 46 213,74 (1R = 380,26 USD = 0,82%), czyli 0,1% pod dołkiem H1 05:00 (46 260), w obrębie strefy. Ocena C, 50×. Cele: a 48 115 (4R), d 48 412 (przeciwna strefa), b i b2 TP1 2R 47 354,5 i dalej do 7R, c TP1 1R 46 974,3 i trailing.
- Przez 7 godzin cena stała w przedziale ok. 46 230–46 650. Najniżej była w świecy H1 10:00 (46 227,7): 0,96R pod wejściem, do stopu zostało ok. 14 USD.
- O 13:00 świeca H1 poszła w górę o 2,0% (szczyt 47 422,3, wolumen 5 703 BTC, MFE 2,18R). O 13:10 TP1 wzięli b, b2 (2R) i c (1R).
- O 14:00 świeca M15 spadła z 47 059,9 do 45 852,4 (−2,6%, ok. 4,6 tys. BTC) i zamknęła się na 46 491,0. O 14:01 padły stopy wszystkich pięciu botów (i bota e, patrz niżej).
- Nadzorca nie ingerował: wcześniejsze wyjście wg Węża pkt 8 wymaga zamkniętej świecy H1 z CHoCH przeciw pozycji albo nieudanego wybicia, a żadna zamknięta świeca H1 od 06:15 nie zamknęła się pod poprzednim dołkiem (10:00: 46 362 nad dołkiem 09:00 46 314,8).

| bot | prowadzenie | wynik netto | USDT | konto | suma R netto od startu (opis) |
|---|---|---|---|---|---|
| a | cel 4R, bez TP1 | −1,23R | −105,78 | 755,27 | −1,55R (N 4) |
| b | TP1 2R, reszta do 7R, stop zostaje | +0,27R | +28,65 | 1083,94 | +1,39R (N 4) |
| b2 | jak b, stop za swingiem H1 po TP1 | +0,27R | +24,89 | 941,68 | +0,60R (N 5) |
| c | TP1 1R + trailing | −0,23R | −18,75 | 801,67 | −0,90R (N 5) |
| d | cel w przeciwnej strefie | −1,23R | −108,65 | 775,73 | −2,39R (N 2) |

(N różni się, bo nie wszystkie boty miały każde wejście: a i b były 17.12 09:00 jeszcze w pozycji, d pomija wejścia bez strefy docelowej.)

**Czego to uczy** (jedno wspólne wejście, to tylko opis)
- Ten sam przebieg dał trzy różne wyniki wyłącznie przez prowadzenie: a i d −1,23R, c −0,23R, b i b2 +0,27R. TP1 na 2R dał 1,50R więcej niż brak TP1, TP1 na 1R dał 1,00R więcej. Przy MFE 2,18R oba TP1 były w zasięgu, przy poprzednim wspólnym wejściu (19.12, MFE 0,18R) żaden.
- Koszty to 0,23R na transakcję przy stopie 0,82% (0,18% ÷ 0,82%). Przy ciasnym stopie koszt w R jest większy, a TP1 w c zjadły właśnie koszty (brutto 0,00R, netto −0,23R).
- Po TP1 stopy reszty nie ruszyły (b: z konfiguracji, b2 i c: w dzienniku brak zdarzenia stop_przesuniety). Reszta wróciła do −1R, zgodnie z regułami.
- To trzecia strata z rzędu ze stopem 0,1% pod dołkiem w obrębie strefy (17.12 10:31, 19.12 21:15, 20.12 14:01). Tym razem stop zebrał zrzut 2,6% w jednej świecy, który wyszedł 0,58% pod dolny brzeg strefy (45 852,4 wobec 46 120,1), a po nim cena wróciła nad strefę (zamknięcie świecy 46 491,0).
- Ten sam zrzut zebrał stop bota e (long od 19.12 18:15, stop 1% pod dalszym brzegiem strefy 46 554 = 46 088,46; dołek zrzutu leży 1,51% pod tym brzegiem). Bufor 1% nie pomógł, bufor 1,5% (45 855,7) też by padł o ok. 3 USD.
- Dane doradcze: delta przeciw pozycji w 11 z 32 kwadransów, najdłużej 3 z rzędu; przed zrzutem tylko −12,5% i −5,1%; OI 35 952 → 34 792 (−1 172 BTC w ostatnim kwadransie, na zrzucie); funding +0,0055–0,010%. Ostrzeżenia przed zrzutem nie było. Dane doradcze nie mają testu na historii.
- Bot e (epoka 3, nie jest nadzorowany): po stopie wszedł o 14:15 w short na świeżej strefie podaży 47 053,9–47 422,3, już po zrzucie, z celem 0,03R od wejścia i stopem 2,96%. Cel padł po minucie (−0,03R). Odwrócenie w long po tym celu nie weszło; opis i przypuszczenie o przyczynie w `lessons/btc_touch_e.md`.

**Co można sprawdzić (jedna hipoteza, zapisana przed testem)**
- Hipoteza: bufor stopu za dalszym brzegiem strefy powinien wynikać z rozkładu knotów pod strefę (np. 80. percentyl), a nie z okrągłej liczby (0,1 / 0,5 / 1,0 / 1,5%). Dziś knot sięgnął 0,58% pod dalszy brzeg strefy a–d (bufor 0,5% by nie wystarczył, 1,0% i 1,5% tak) i 1,51% pod brzeg strefy e (ani 1,0%, ani 1,5% nie wystarczyło).
- Uzasadnienie: Wąż v2.0 pkt 7 (stop za najwyraźniejszym dołkiem + 0,5–1,5%); dwa punkty (0,58% i 1,51%) to opis, nie rozkład, a wybór bufora na ich podstawie byłby dopasowaniem do jednego zdarzenia.
- Jak sprawdzić: `replay.py` na 560 wyzwoleniach CHoCH (warianty a i b2) oraz 751 dotknięciach (e): dla każdego wejścia największy wychył ceny pod dalszy brzeg strefy (long) albo nad niego (short) w ciągu 24 h w procentach; rozkład (mediana, percentyle 70 / 80 / 90); wynik netto w R dla stopu na tych percentylach wobec stałych buforów 0,1 / 0,5 / 1,0 / 1,5%; koszty 0,18%, mniejsza pozycja przy szerszym stopie liczona w R; osobno obie połowy roku. Brać pod uwagę tylko, jeśli lepiej w obu. Zbiega się z hipotezami z 20.12 (bufor stopu) i z testem B01–B15 dla e.

**Pewność:** N = 1 wspólne wejście (pięć botów to to samo), bot e w epoce 3 N = 2; N < 20. Nic to nie mówi o skuteczności żadnego wariantu ani bufora stopu.

## 2026-12-20 (niedziela): przegląd tygodniowy, stan na 18:51 UTC

**Co się stało** (od przeglądu z 13.12)
- Zamknięte transakcje botów (suma R netto, wszystkie pozycje od startu): a 4 (−1,55R), b 4 (+1,39R), b2 5 (+0,60R), c 5 (−0,90R), d 2 (−2,38R, wchodzi dopiero od 19.12), e w epoce 3 po 2 transakcjach (−1,18R). Konta: a 755, b 1084, b2 942, c 802, d 776, e 960 USDT.
- Dwie ostatnie wspólne transakcje (19.12 21:15 i 20.12 06:15) skończyły się stopem; opis w dwóch wpisach z 20.12.
- Teraz otwarta jest tylko pozycja bota e: long od 20.12 15:15 po 46 265,6 (stop 45 393,9, cel 47 053,9, ocena C). Cena 46 745, czyli ok. +0,55R, MFE 0,83R. Tryb góra-dół jest w main, nadzorca w tej pozycji nie ingeruje.

**Sprawdzenie obiecane na dziś: co by było bez interwencji nadzorcy** (świece M15 z `_shared/m15.json`, 48 h po zamknięciu; stopy b2/c liczone jako stałe 48 258, bez dalszego przesuwania za swingami H1)

| zamknięcie | bot | wynik z interwencją | bez interwencji w 48 h | różnica |
|---|---|---|---|---|
| short z 13.12, wyjście 14.12 03:02 | a | +1,41R | cel 46 689,6 o 14.12 11:30: +3,78R | −2,37R |
| | b | +1,60R | cel 45 485 o 14.12 22:45: +4,28R | −2,68R |
| | b2 | +1,60R | cel 45 485 o 14.12 22:45: +4,28R | −2,68R |
| | c | +1,10R | stop 48 258 ani cel 40 266 nie padły; dołek 43 644,6 (15.12 06:45), ok. 11,6R poniżej wejścia; wynik nierozstrzygnięty | brak |
| short z 15.12, wyjście 17.12 10:54 | a | −0,58R | stop 45 896 o 17.12 12:30: ok. −1,07R | +0,49R |
| | b | +0,67R | stop 45 896 po TP1 o 17.12 12:30: ok. +0,43R | +0,24R |

- Najwyższy szczyt w 48 h po pierwszym zamknięciu to 47 665 (stop 48 697 daleko), po drugim 47 458 (cel 40 895 i 37 895 nie padły).
- Saldo dwóch interwencji: a −1,88R, b −2,44R (b2 −2,68R, tylko pierwsza). Jedna interwencja kosztowała dużo, druga trochę zaoszczędziła. Sama liczba przypadków (2) nie pozwala na wniosek o regule „nieudane wybicie / CHoCH H1”.
- Dodatkowo bot e, long z 14.12 09:15 (stop 46 737,6): szerszy stop 0,5% (46 550) padł 14.12 16:45, cel 48 412 w ciągu 48 h nie padł (szczyt 47 277,6). Szerszy stop by tu nie pomógł; to potwierdza wpis z 14.12.

**Zestawienie `btc_odbicia`** (zamknięte 523 dotknięcia; 3 otwarte pominięte; czysty przypadek przy stopie 1R to ok. 50% / 33% / 25%)

| dotknięcie | N historia / na żywo | 1R / 2R / 3R, historia | 1R / 2R / 3R, na żywo | śr. R netto, historia / na żywo |
|---|---|---|---|---|
| 1 | 254 / 16 | 42% / 19% / 12% | 50% / 38% / 19% | −0,60 / −0,25 |
| 2 | 65 / 10 | 54% / 29% / 25% | 50% / 20% / 10% | −0,23 / −0,53 |
| 3 | 48 / 6 | 54% / 29% / 23% | 33% / 17% / 17% | −0,24 / −0,53 |
| 4+ | 115 / 9 | 61% / 36% / 18% | 11% / 11% / 11% | −0,15 / −0,83 |
| razem | 482 / 41 | 49% / 25% / 16% | 39% / 24% / 15% | −0,41 / −0,49 |

**Czego to uczy** (tylko opis)
- W danych historycznych pierwsze dotknięcie strefy odbija się najsłabiej (42% do 1R, −0,60R), kolejne dotknięcia lepiej (53–61% do 1R, −0,15 do −0,27R). Różnica ok. 10 punktów procentowych przy N 254 wobec 75 i więcej to mniej niż dwa błędy standardowe.
- Na żywo (N 41, w grupach 6–16) jest odwrotnie: pierwsze dotknięcie najlepsze, 4+ najgorsze. Przy tak małych grupach to szum, nie przeciwny dowód.
- Wszystkie grupy mają ujemną średnią R netto. Przy stopach ok. 1% koszt 0,18% to ok. 0,2R na transakcję, więc sam koszt tłumaczy sporą część minusa.
- Bot e (wejście na pierwszym dotknięciu) gra więc dokładnie w tej grupie, która w historii wychodzi najgorzej. Opis, nie wniosek.

**Co można sprawdzić (jedna hipoteza, zapisana przed testem)**
- Hipoteza: wejście w strefę dopiero od drugiego dotknięcia (po tym, jak pierwsze dotknięcie dało odbicie co najmniej 1R) daje lepszą średnią R netto niż wejście na pierwszym dotknięciu.
- Uzasadnienie: w `odbicia.csv` pierwsze dotknięcie ma 42% do 1R, drugie i kolejne 53–61%; strefa, która już raz zatrzymała cenę, ma dowód, że ktoś jej broni (odwrotność wpisu z 16.12 o świeżej strefie).
- Jak sprawdzić: `replay.py` na 751 dotknięciach, podział na numer dotknięcia 1 oraz 2 i więcej, ten sam stop (bufor 1,0%) i cel (przeciwna strefa oraz stały 4R), koszty 0,18%, mniejsza liczba wejść liczona w R na kwartał; osobno obie połowy roku. Uwzględnić, że w drugiej grupie część dotknięć zdarza się w trendzie ciągłym przez strefę (wtedy stop pada częściej). Brać pod uwagę tylko, jeśli lepiej w obu połowach.

**Pewność:** N = 523 zamknięte dotknięcia w `btc_odbicia`, ale na żywo tylko 41 (w grupach 6–16); N < 20 w każdej grupie na żywo. Dwie interwencje nadzorcy to N = 2. Transakcje botów: a/b/b2/c po 4–5 wspólnych wejść, d 2, e w epoce 3 2. Nic z tego nie mówi jeszcze o skuteczności żadnego wariantu.

## 2026-12-20 (wieczór): przegląd wszystkich botów, propozycje poprawek i sprostowanie do wpisu z niedzieli

Na prośbę użytkownika. Nic nie zmieniono w konfiguracjach ani poleceniach; wszystko poniżej to hipotezy do testu. O zmianach decyduje użytkownik.

**Co sprawdzono (eksploracja, nie test)**
- 398 dotknięć z `btc_odbicia/odbicia.csv` w oknie M15 z `_shared/m15.json` (19.10–20.12.2026), wejście wg pliku, stop za dalszym brzegiem strefy + bufor, koszt 0,18% (w R = 0,0018 ÷ odległość stopu), trzy cele 1R / 2R / 3R po 1/3, przy świecy ze stopem i celem naraz liczony stop. Limit stopu 5%.
- Wspólna próba, bufor 0,1%: brutto −0,09R, koszt 0,24R, netto −0,32R. Bufor 1,0%: brutto −0,12R, koszt 0,10R, netto −0,22R. Cała poprawka przy szerszym stopie to mniejszy koszt w R; selekcja wejść nie wyszła lepsza.
- Bufor 1,0% był lepszy od 0,1% w obu połowach okna (cel 4R: −0,33 wobec −0,48R; cel 2R: −0,22 wobec −0,29R; trzy cele: −0,22 wobec −0,31R). Bufory 0,5% i 1,5% nie były spójnie lepsze, 1,5% było gorsze. Żaden wariant nie dał wyniku dodatniego.
- Ograniczenia: 62 dni jednego, spadkowego rynku (ok. 85 tys. → 46 tys.), dotknięcia nakładają się w czasie, więc nie są niezależnymi próbami, świece M15, kryterium „obie połowy roku” niespełnione (brak rocznych danych do `replay.py`).

**Sprostowanie do wpisu z niedzieli 20.12 (hipoteza o numerze dotknięcia)**
- W tej samej symulacji przy buforze 1,0% pierwsze dotknięcie (N 166) daje −0,09R, a drugie i kolejne (N 232) −0,31R. Przy buforze 0,1% jest odwrotnie: −0,43R wobec −0,22R. Znak różnicy zależy od bufora, więc hipoteza „wejście dopiero od drugiego dotknięcia” jest słabsza, niż opisano, i nie ma wspierających danych poza historyczną różnicą ok. 10 punktów procentowych (mniej niż dwa błędy standardowe). Zostaje zapisana jako hipoteza, ale bez priorytetu.

**Propozycje (każda jako hipoteza, kolejność wg priorytetu)**
1. Błąd odwrócenia w trybie góra-dół (e). Gdy cel pada w tej samej świecy M15, na której bot wszedł, odwrócenie przepada (warunek `czas świecy ≥ czas wyjścia`, ta świeca jest już obsłużona; 20.12 14:15–14:16). Wniosek z lektury kodu, niepotwierdzony. Sprawdzenie: odtworzyć przypadek w `sim_live.py` i porównać z `replay.py`. Poprawka kodu jest w `main`, więc decyzja użytkownika.
2. Dolny próg odległości do celu (e). Wejście z 20.12 14:15 miało cel 0,08% od wejścia (0,03R) przy kosztach 0,18%, więc strata była pewna (−0,03R). Hipoteza: próg np. ≥ 0,4% ceny albo min. 0,5R poprawia wynik netto. Zmienia zapis „bez minimum” z 17.12, więc decyzja użytkownika. Sprawdzenie: wariant F10 z progami 0 / 0,5 / 1R na 751 dotknięciach, osobno obie połowy roku, brać pod uwagę tylko, jeśli lepiej w obu.
3. Bufor stopu ok. 1% zamiast 0,1% w a, b, b2, c, d (Wąż v2.0 pkt 7: 0,5–1,5%), uzasadniony kosztem w R, nie ochroną przed knotami (zrzut z 20.12 pobił nawet bufor 1,5%). Sprawdzenie: `replay.py` na 560 wyzwoleniach CHoCH (a i b2) oraz 751 dotknięciach (e), bufory 0,1 / 0,5 / 1,0 / 1,5% i rozkład knotów (percentyle 70 / 80 / 90), koszty 0,18%, osobno brutto i koszt w R, obie połowy roku.
4. Rozjazd dokumentów i configów. W `feat/skaner-patternow` `configs/btc_touch_e.json` i `SUPERVISOR.md` to nadal epoka 2 (brak epoki 3 z PR #12), a w `commands/` nie ma plików dla d i e. Nadzorca czyta tę gałąź, bot działa z `main`. Sprawdzenie: merge `main` do `feat/skaner-patternow`. Decyzja użytkownika.
5. Wielkość ryzyka. Ryzyko 10 / 15 / 20% konta na transakcję (ocena C / B / A) sprawia, że saldo w USDT odzwierciedla głównie rozmiar pozycji (a: 755 USDT po 4 transakcjach, trzy straty z rzędu ≈ −35% konta). Do porównań wariantów używać R, nie salda; nie zmieniać zasad procedury.

**Czego nie ruszać:** boty a–d. W historii wejścia CHoCH były dodatnie (b +0,51R przy N 55, b2 +0,33R przy N 80 w replayu), a na żywo mają 4–5 transakcji. Dwie interwencje nadzorcy z 14.12 i 17.12 to N = 2 (patrz wpis z niedzieli).

**Pewność:** symulacja 398 nakładających się dotknięć z 62 dni (N na żywo 41), błąd odwrócenia z lektury kodu bez odtworzenia. N < 20 dla botów a–e na żywo. To opis i hipotezy, nie wnioski o skuteczności.

## 2026-12-26: long 24.12 22:15, wspólny dla a, b, b2, c (stop b2 i c 03:57 UTC, wyjście nadzorcy a i b 04:53 UTC)

**Co się stało**
- 24.12 o 22:15 cztery boty kupiły po 48 784,8 przy strefie popytu H1 48 138,6–48 558,3 (absorpcja 1815 BTC; CHoCH M15 po 14 świecach od dotknięcia, wolumen 1,64× średniej z 20 świec). Stop 48 127,42 (1R = 657,38 USD = 1,35%), ocena C, 30×. Bot d pominął wejście: do przeciwnej strefy H4 (49 346,9) było tylko 0,86R, a d wymaga 2R.
- Po 17 minutach (22:32) c wziął TP1 1R po 49 442,2. 25.12 o 07:52 b i b2 wzięły TP1 2R po 50 099,55. Szczyt 50 666,5 (25.12 ok. 10:39) dał MFE 2,86R. Potem cena oddawała zysk: niższe szczyty H1 (50 666,5 / 50 286,6 / 50 118,4) i dołki 49 084,7–49 250,0.
- b2 i c przesuwały stop za dołek H1 z buforem 0,5%: 48 910,82, potem (25.12 23:00) 49 003,75. 26.12 o 03:45 świeca M15 spadła z 49 442,4 do 48 833,0 (zamknięcie 48 992,6, 2010 BTC) i o 03:57 stop zamknął b2 i c po 48 890,7.
- Świeca H1 03:00 zamknęła się na 48 992,6 (wolumen 3373 BTC, 1,47× średniej 24 h), pod dołkami 49 250,0, 49 156,6 i 49 084,7. Od 25.12 03:00 to pierwsze zamknięcie H1 pod którymkolwiek z nich (najniższe wcześniejsze zamknięcie 49 315,8). Po niej świeca 04:00 nie odzyskała żadnego z tych dołków (szczyt 49 041,7). To warunek z Węża pkt 8 (zamknięta H1 z CHoCH przeciw pozycji).
- O 04:53 nadzorca wydał `close_now` dla a i b (te same pozycje; polecenia w `commands/`). Oba bot wykonał po 48 937,0.

| bot | prowadzenie | wyjście | wynik netto | USDT | konto | suma R netto od startu (opis) |
|---|---|---|---|---|---|---|
| a | cel 4R, bez TP1 | nadzorca 04:53 | +0,10R | +7,78 | 763,05 | −1,45R (N 5) |
| b | TP1 2R, stop początkowy zostaje | TP1 + nadzorca 04:53 | +0,99R | +107,01 | 1190,95 | +2,37R (N 5) |
| b2 | TP1 2R + stop za dołkiem H1 | stop 03:57 | +0,95R | +89,65 | 1031,33 | +1,56R (N 6) |
| c | TP1 1R + trailing | stop 03:57 | +0,45R | +36,24 | 837,91 | −0,44R (N 6) |
| d | cel w przeciwnej strefie | pominięte (0,86R < 2R) | — | — | 775,73 | −2,38R (N 2) |

**Czego to uczy** (jedno wspólne wejście, to tylko opis)
- Ten sam przebieg dał cztery wyniki wyłącznie przez prowadzenie: a +0,10R, c +0,45R, b2 +0,95R, b +0,99R. a bez TP1 oddał prawie cały ruch (z MFE 2,86R zostało 0,23R brutto), b i b2 zabrały +1,0R z TP1 2R przed zwrotem, c tylko +0,5R z TP1 1R. Drugi raz po 20.12 TP1 2R wyraźnie pomógł; tym razem ruch sięgnął 2,86R, więc 2R było w zasięgu, a przy poprzednim wspólnym wejściu z 19.12 (MFE 0,18R) żadne TP1 nie.
- Trailing b2 (stop za dołkiem H1 − 0,5%) zamknął resztę 56 minut przed nadzorcą, po 48 890,7 wobec 48 937,0, a wynik wyszedł prawie ten sam (+0,95R wobec +0,99R; różnica dla połowy pozycji ok. 0,04R). Mechaniczny trailing i ręczne wyjście na CHoCH H1 dały tu to samo.
- To trzecia interwencja nadzorcy (14.12, 17.12, 26.12). Dwie pierwsze kosztowały a łącznie −1,88R (wpis z 20.12). Ocena tej: a i b zamknięte po 48 937,0; sprawdzenie, co by było bez niej (czy cena w 48 h, do 28.12 04:53, doszła do stopu 48 127,4 albo celu a 51 414,3 / b TP2 53 386,4), zostaje na kolejne przeglądy. Dziś nie wnioskuję.
- Koszt na transakcję 0,13R przy stopie 1,35% (a: brutto 0,23R, netto 0,10R). Stop 0,1% pod dołkiem nie był testowany (MAE a 0,12R).
- Dane doradcze: delta przeciw pozycji w 64 z 123 kwadransów, najdłużej 6 z rzędu; przed świecą zrzutu −26,9 / −9,8 / −3,6 / +15,2%, na zrzucie −22,4%, więc wyraźnego ostrzeżenia nie było. OI rósł razem z ceną (37 914 → 40 491), na zrzucie spadł do 40 097; funding −0,0102% do +0,0075%. Bez testu na historii to tylko tło.
- Bot e (epoka 3, nie jest nadzorowany): bez pozycji i bez nowej transakcji od stopu z 25.12 09:42.

**Co można sprawdzić (jedna hipoteza, zapisana przed testem)**
- Hipoteza: po TP1 reszta pozycji wychodzi lepiej (w R netto) przy wyjściu na zamknięciu H1 pod ostatnim dołkiem strukturalnym (long) albo nad szczytem (short) niż przy stałym stopie początkowym (b), i nie gorzej niż przy trailingu za dołkiem H1 z buforem 0,5% (b2).
- Uzasadnienie: dziś b z wyjściem na CHoCH H1 (+0,99R) wyszło prawie tak jak b2 z trailingiem (+0,95R); stały stop początkowy dałby b ok. +0,5R brutto (jeśli cena doszłaby do 48 127,4). Jedna transakcja, więc to punkt wyjścia do testu, nie dowód. Zbiega się z hipotezą z 20.12 o buforze stopu.
- Jak sprawdzić: `replay.py` na 560 wyzwoleniach CHoCH (a i b2), trzy warianty po TP1 2R: stały stop początkowy, trailing 0,5% za dołkiem H1, wyjście na zamknięciu H1 pod ostatnim fraktalnym dołkiem (w = 2); koszty 0,18%; wynik netto w R, osobno obie połowy roku; brać pod uwagę tylko, jeśli lepiej w obu. Uwzględnić, że wyjście na zamknięciu H1 ma opóźnienie (dziś 56 min po stopie trailingu).

**Pewność:** N = 1 wspólne wejście (cztery boty to ta sama pozycja), interwencje nadzorcy N = 3 (ocena tej z 26.12 otwarta do 28.12 04:53), boty a–d po 2–6 transakcji; N < 20. Nic z tego nie mówi jeszcze o skuteczności żadnego wariantu.

## 2026-12-27 (niedziela): przegląd tygodniowy, stan na 18:51 UTC

**Co się stało** (od przeglądu z 20.12)
- Zamknięte transakcje botów (suma R netto od startu, N): a 5 (−1,45R), b 5 (+2,37R), b2 6 (+1,56R), c 6 (−0,44R), d 2 (−2,38R), e w epoce 3 8 (−0,28R). Konta: a 763, b 1191, b2 1031, c 838, d 776, e 994 USDT.
- W tym tygodniu jedno wspólne wejście zamknięte (24.12 22:15, wpis z 26.12) i jedno otwarte: long od 27.12 14:45 po 49 900,9 (stop 49 498,65 = 0,81%, ocena A, 50×) w a, b, b2 i c; d bez pozycji. Cena 50 135,2, czyli +0,58R (MFE 1,36R, MAE 0,41R). c wziął TP1 1R o 17:59 po 50 303,15; TP1 2R b i b2 (50 705,4) jeszcze nie padł. Ostatnie zamknięte świece H1 14:00–17:00 mają coraz wyższe dołki (49 548,2 / 49 735,9 / 49 815,0 / 49 834,4); 17:00 zamknęła się na 50 154,7 po knocie do 50 446,2, wewnątrz strefy podaży 49 740,5–50 226,9. Nie ma zamkniętej H1 z CHoCH przeciw longowi ani nieudanego wybicia, więc bez polecenia.
- Bot e (tryb góra-dół w main, nadzorca nie ingeruje): 6 transakcji zamkniętych od 20.12 (3 cele +4,26R, 3 stopy −3,36R, razem +0,90R netto), ostatnia dziś: short od 09:15, stop 17:59, −1,18R (wiersz w `lessons/btc_touch_e.md`). Teraz bez pozycji, czeka na nowe dotknięcie strefy.

**Sprawdzenie obiecane na dziś: co by było bez interwencji z 26.12 04:53** (a i b, `close_now` po 48 937,0; okno 48 h kończy się 28.12 04:53, więc to stan pośredni, nie rozstrzygnięcie). Świece M15 `_shared/m15.json` do 27.12 18:30: dołek 48 637,7 (26.12 10:00), szczyt 50 446,2 (27.12 17:45). Stop początkowy 48 127,4 nie padł, cel a 51 414,3 i TP2 b 53 386,4 też nie. Wartość z bieżącej ceny 50 135,2 (wejście 48 784,8, 1R = 657,38 USD): bez interwencji pozycja a byłaby otwarta na ok. +2,05R brutto wobec +0,23R brutto przy zamknięciu (różnica ok. +1,8R); b (połowa wzięta na TP1 2R) ok. +2,0R brutto wobec +1,12R (różnica ok. +0,9R). To wycena po bieżącej cenie, nie wynik: cena może jeszcze wrócić do stopu do 28.12 04:53, a po tym czasie pozycja trwałaby dalej. Rozstrzygnięcie w pierwszym przeglądzie po 28.12 04:53.

**Zestawienie `btc_odbicia`** (zamknięte 819 dotknięć: 752 historii z okresu 15.10–14.12 i 67 na żywo od 14.12 20:18; 1 otwarte; czysty przypadek przy stopie 1R to ok. 50% / 33% / 25%)

| dotknięcie | N historia / na żywo | 1R / 2R / 3R, historia | 1R / 2R / 3R, na żywo | śr. R netto, historia / na żywo |
|---|---|---|---|---|
| 1 | 514 / 26 | 45% / 28% / 22% | 62% / 38% / 19% | −0,40 / −0,15 |
| 2 | 67 / 17 | 52% / 28% / 24% | 29% / 12% / 6% | −0,26 / −0,79 |
| 3 | 50 / 9 | 52% / 28% / 22% | 22% / 11% / 11% | −0,28 / −0,74 |
| 4+ | 121 / 15 | 59% / 34% / 17% | 7% / 7% / 7% | −0,20 / −0,98 |
| razem | 752 / 67 | 48% / 29% / 21% | 36% / 21% / 12% | −0,35 / −0,58 |

Uwaga: liczba zamkniętych wierszy historii wzrosła od 20.12 z 482 do 752 (plik został uzupełniony; przyczyny nie sprawdzałem), więc liczb z wpisu z 20.12 nie porównuję wprost.

**Czego to uczy** (tylko opis)
- Wynik na żywo wygląda odwrotnie niż w historii: 1. dotknięcie 62% do 1R (N 26), kolejne tylko 20% (8 z 41) i średnio −0,85R netto (3 cele, 38 stopów). W historii różnica jest odwrotna i mała: 45% (N 514) wobec 55% (N 238) do 1R.
- Dotknięcia nie są niezależne. Gdy jedna świeca wybija stop kilku wpisów w tej samej strefie, to jedno zdarzenie liczone wiele razy. Dziś o 18:00 jeden knot do 50 446,2 zamknął stopem dwa wpisy w strefie podaży 49 740,5–50 226,9 (2. i 1. dotknięcie, po −1,19R). Po zgrupowaniu (ta sama strefa, ten sam kierunek, to samo wyjście) 752 dotknięcia historii to 228 klastrów (największy 63 dotknięcia), a 67 na żywo to 38 klastrów (największy 5).
- Średnia R netto na klaster (każdy klaster liczony raz) wygląda inaczej niż średnia na dotknięcie: historia, 1. dotknięcie +0,02R (175 klastrów) wobec +0,07R dla 2+ (99 klastrów), a na dotknięcie było −0,40R wobec −0,24R; na żywo 1. dotknięcie −0,12R (25 klastrów) wobec −0,86R dla 2+ (24 klastry, w tym 22 stopy). Duże klastry, czyli seria dotknięć przy przebiciu strefy, są stratne i zdominowały średnią na dotknięcie. Definicja klastra jest moja, przybliżona.
- 24 klastry 2+ na żywo pochodzą z 19 różnych stref (najwięcej, 4 klastry, dała strefa 46 120,1–46 482,5) i z jednego, dwutygodniowego odcinka rynku (14–27.12), więc wyniki są skorelowane, a efektywne N jest mniejsze, niż wynika z liczby klastrów.

**Co można sprawdzić (jedna hipoteza, zapisana przed testem; uzupełnia hipotezę z 20.12 o wejściu od 2. dotknięcia)**
- Hipoteza: po policzeniu zdarzeń jako klastrów (ta sama strefa, kierunek i wyjście) różnica między 1. a kolejnymi dotknięciami w historii jest bliska zera, więc przewaga „wejścia od 2. dotknięcia” z wpisu z 20.12 wynikała z ważenia dużymi, stratnymi klastrami przebić.
- Uzasadnienie: średnia R netto na klaster to +0,02R (1.) i +0,07R (2+) wobec −0,40R i −0,24R na dotknięcie; na żywo kierunek jest przeciwny (−0,12R wobec −0,86R), ale przy 24 klastrach z 19 stref i jednego odcinka rynku.
- Jak sprawdzić: w `odbicia.csv` (752 wiersze historii) policzyć średnią R netto na klaster według numeru dotknięcia pierwszego wpisu w klastrze (1 vs 2+), osobno obie połowy okresu 15.10–14.12, z błędem standardowym liczonym po klastrach; dopiero jeśli znak różnicy jest ten sam w obu połowach i różnica przekracza dwa błędy, uruchomić `replay.py` na wejściach od 2. dotknięcia (te same stopy z buforem 1,0%, koszty 0,18%, wynik w R netto na klaster). Dopisać do `replay.py` rozróżnienie klastra, jeśli go nie ma.

**Pewność:** N = 819 zamkniętych dotknięć, ale to 266 klastrów (228 + 38), na żywo 67 dotknięć w 38 klastrach, a w grupie 2+ na żywo 24 klastry z 19 stref. Interwencje nadzorcy N = 3, ocena tej z 26.12 otwarta do 28.12 04:53. Bot e w epoce 3 N 8, wspólne boty a–c po 5–6, d 2; N < 20 wszędzie poza historią `btc_odbicia`. Nic z tego nie mówi jeszcze o skuteczności żadnego wariantu ani o zmianie zasad.

## 2026-12-27 (wieczór): long 27.12 14:45, wspólny dla a, b, b2, c (stop 21:24 UTC; c po TP1)

**Co się stało**
- 27.12 o 14:45 a, b, b2 i c kupiły po 49 900,9 przy strefie popytu H1 49 230,1–49 567,5 (knot świecy H1 13:00, wiek strefy 0,5 h, absorpcja 1505 BTC). CHoCH M15 po 2 świecach od dotknięcia (dołek H1 14:00 49 548,2), wolumen 2,02× MA20, korpus świecy 0,36 zakresu. Stop 49 498,65 (1R = 402,25 USD = 0,81%), ocena A (pierwsza A w a–c), ryzyko 20% konta, 50×. d pominął wejście (`pominięte_miejsce`, `room` 10,0).
- Wejście leżało wewnątrz strefy podaży H1 49 740,5–50 226,9, dotykanej od 12:15; do jej górnego brzegu było 326,0 USD (0,81R). c wziął TP1 1R o 17:59 po 50 303,15. Knot do 50 446,2 (H1 17:00, MFE 1,36R) sięgnął nad strefę, ale zamknięcia H1 17:00–19:00 (50 154,7 / 50 171,7 / 50 173,5) zostały w niej, a 2R (50 705,4, TP1 b i b2) nie padło (zabrakło 259 USD).
- Po 20:00 cena spadała: M15 20:30 (751 BTC, delta −39,3%) i 20:45 (804 BTC, −27,4%), H1 20:00 zamknęła się na 49 737,7. O 21:24 stop 49 498,65 zamknął wszystkie cztery; M15 21:15 sięgnęło 49 434,1 (64,5 USD = 0,16R pod stopem). O 21:50 cena 49 552,4 jest znów w strefie popytu, a jej dalszy brzeg 49 230,1 nie został dotknięty.

| bot | prowadzenie | wyjście | wynik netto | USDT | konto | suma R netto od startu (opis) |
|---|---|---|---|---|---|---|
| a | cel 4R, bez TP1 | stop 21:24 | −1,22R | −186,40 | 576,65 | −2,67R (N 6) |
| b | TP1 2R (nie padł), stop początkowy | stop 21:24 | −1,22R | −290,93 | 900,01 | +1,15R (N 6) |
| b2 | TP1 2R (nie padł) + trailing | stop 21:24 | −1,22R | −251,94 | 779,39 | +0,34R (N 7) |
| c | TP1 1R + trailing | TP1 17:59, stop 21:24 | −0,22R | −37,11 | 800,80 | −0,66R (N 7) |
| d | cel w przeciwnej strefie | pominięte (`room` 10,0) | — | — | 775,73 | −2,38R (N 2) |

**Czego to uczy** (jedno wspólne wejście, tylko opis)
- Pierwsza ocena A kosztowała najwięcej: −1,22R przy ryzyku 20% konta to −24,4% salda (a 763,05 → 576,65, b 1190,95 → 900,01, b2 1031,33 → 779,39); konto a jest 42,3% pod startem 1000. Dla b2 (N 7) średnia R netto wg oceny to C +0,94R (N 3), B −0,42R (N 3), A −1,22R (N 1), czyli kolejność odwrotna niż ocena, ale przy takim N to szum, nie sygnał.
- `room` 10,0 nie znaczy „wolne miejsce”. W `engine.py` (linia z `opp`, tak samo `touch.py`) liczone są tylko przeciwne strefy z dolnym brzegiem nad ceną wejścia, więc wejście wewnątrz przeciwnej strefy dostaje 10,0 (limit). Dziś to zmieniło obraz wejścia: bot widział „brak oporu”, a cena stała w strefie podaży H1 z trzema wcześniejszymi dotknięciami. Dla d to znaczyło pominięcie (brak strefy docelowej), więc brak jego straty wynika z tej samej luki, nie z oceny oporu. Czy wcześniejsze wejścia też leżały w przeciwnej strefie, nie sprawdzałem (historia stref nie jest w `swingbot-data`).
- Stop 0,1% pod dołkiem H1 14:00 (49 548,2) leżał wewnątrz strefy, 268,5 USD nad jej dalszym brzegiem. Knot po stopie sięgnął tylko 64,5 USD (0,16R) pod niego; bufor 0,5% (stop ok. 49 300,5) by nie padł, a cena o 21:50 jest znów nad stopem początkowym. To drugi raz (po 19.12), gdy cena wróciła nad stop po knocie 24–65 USD pod nim; 20.12 poszła dalej w dół (MAE 1,95R). Dopisuje punkt do hipotezy o buforze z 20.12 i 26.12, nie nową hipotezę.
- Nadzorca nie miał tu okazji do wyjścia z Węża pkt 8. H1 20:00 zamknęła się o 21:00 na 49 737,7, pod czterema ostatnimi dołkami H1 (50 095,1 / 50 058,7 / 49 834,4 / 49 815,0), ale o 1,8 USD nad dołkiem 15:00 (49 735,9) i 189,5 USD nad dołkiem wejścia; to sygnał graniczny, zależny od definicji CHoCH. Stop padł 24 minuty po tej świecy, a przeglądy są co godzinę (:51). Hipotetyczne wyjście po 49 737,7 dałoby a, b i b2 −0,63R netto zamiast −1,22R, a c ok. +0,08R zamiast −0,22R. To scenariusz z perspektywy czasu, nie ocena decyzji; interwencje nadzorcy nadal N 3.
- TP1 w tej serii: b2 minus c (ten sam trailing, różni się TP1 2R wobec 1R) na 7 wspólnych wejściach to +0,50R (13.12), +0,50R (15.12), 0 (17.12), 0 (19.12), +0,50R (20.12), +0,50R (24.12), −1,00R (27.12), razem +1,00R. TP1 2R wygrywa +0,50R, gdy ruch dojdzie do 2R, a przegrywa 1,00R, gdy utknie między 1R a 2R (dziś MFE 1,36R).
- Dane doradcze: delta przeciw pozycji w 14 z 27 kwadransów, najdłużej 2 z rzędu; ostrzeżenie pojawiło się dopiero 20:30–20:45 (−39,3% i −27,4% na 751 i 804 BTC), OI spadł 38 714 → 38 418 razem z ceną; funding od −0,0018% do −0,0001%. Wyłącznie doradcze, bez testu na historii.
- Bot e (epoka 3, nie jest nadzorowany): bez nowej transakcji od stopu z 17:59.

**Co można sprawdzić (jedna hipoteza, zapisana przed testem)**
- Hipoteza: wejścia CHoCH, w których cena wejścia leży wewnątrz aktywnej przeciwnej strefy (long w strefie podaży, short w strefie popytu), mają niższą średnią R netto niż wejścia z realnym miejscem do przeciwnej strefy (`room` ≥ 2R).
- Uzasadnienie: dziś long wszedł w strefę podaży H1 (do górnego brzegu 0,81R), przebił ją knotem i spadł pod stop, a `room` pokazało 10,0 (limit zamiast ok. 0). Wąż v2.0 pkt 8 każe liczyć przeszkodę po drodze. Jedna transakcja, więc to punkt wyjścia do testu, nie dowód.
- Jak sprawdzić: w `engine.py` i `touch.py` dopisać cechę `in_opp` (istnieje aktywna przeciwna strefa z dolnym brzegiem ≤ cenie wejścia ≤ górny brzeg), policzyć na 560 wyzwoleniach CHoCH liczbę wejść z `in_opp` oraz średnią R netto z `in_opp` i bez, osobno obie połowy roku, z błędem standardowym; to samo na 751 dotknięciach. Brać pod uwagę tylko, jeśli znak różnicy jest ten sam w obu połowach, a różnica przekracza dwa błędy. Brakuje rocznych danych badawczych (`h1.json`, `m15.json`, `fp_btc.pkl`), więc test wymaga ich uzupełnienia. Kodu i konfiguracji nie zmieniam.

**Pewność:** N = 1 wspólne wejście (cztery boty to ta sama pozycja), ocena A N 1; interwencje nadzorcy N 3 (ocena tej z 26.12 otwarta do 28.12 04:53); boty a–d po 2–7 transakcji; N < 20. Nic z tego nie mówi jeszcze o skuteczności żadnego wariantu ani o zmianie zasad.

## 2026-12-28: dopisek, sprawdzenie interwencji z 26.12 po 48 h (bez nowej transakcji)

**Co się stało.** Wyjście nadzorcy dla a i b (26.12 04:53, po 48 937,0) miało sprawdzenie po 48 h, do 28.12 04:53. Wynik: cena w tym czasie ani razu nie doszła do stopu początkowego 48 127,4 (najniższy kurs 48 215,9, M15 28.12 04:15, czyli 0,13R nad nim), ani do celu a 51 414,3 (najwyższy 50 446,2, M15 27.12 17:45), ani do TP2 b 53 386,4. Pozycja bez interwencji byłaby wciąż otwarta: ok. −0,70R brutto o 04:53 i −0,58R o 05:51 (48 404,0).

**Czego to uczy.** Na tę chwilę wyjście na zamkniętej H1 pod dołkami dało a ok. +0,9R brutto więcej (+0,23R wobec ok. −0,70R), b ok. +0,4…+0,5R brutto więcej. To nie jest rozstrzygnięcie: stop jest 0,42R pod ceną, a limit 240 h jeszcze nie minął, więc ta pozycja nadal może zakończyć się stopem albo celem. Interwencje z 14.12 i 17.12 kosztowały a łącznie −1,88R (wpis z 20.12), więc bilans trzech interwencji dla a jest dziś otwarty i zależy od tego, jak skończy się ścieżka bez interwencji.

**Co można sprawdzić.** Bez nowej hipotezy: dotyczy jej ta z wpisu 26.12 (wyjście na zamknięciu H1 pod ostatnim dołkiem strukturalnym wobec stałego stopu i trailingu 0,5%), do sprawdzenia w `replay.py` na 560 wyzwoleniach, osobno obie połowy roku.

**Pewność:** interwencje nadzorcy N = 3, każda to inna ścieżka; N < 20, żaden wniosek o skuteczności reguły.

## 2026-12-30: short 30.12 04:00, wspólny dla a, b, b2, c (stop 05:16 UTC)

**Co się stało**
- 30.12 o 04:00 a, b, b2 i c weszły w short po 47 870,1 (stop 48 477,43, 1R = 607,33 USD = 1,27%, ocena B, ryzyko 15% konta, 30×) na strefie podaży H1 (absorpcja 731 BTC, wiek 12,75 h, drugie dotknięcie, CHoCH M15 po 6 świecach, świeca impulsowa, wolumen 1,56× MA20). Cena wejścia leżała wewnątrz strefy popytu H1 47 656,7–47 975,8, tej samej, na której bot e kupił long 28.12 08:15. d pominął wejście (`pominięte_miejsce`, `room_r` 10,0).
- Cena spadła tylko do 47 673,6 (M15 04:00, MFE 0,32R, 16,9 USD nad dolnym brzegiem strefy popytu), potem godzinę stała w 47 850–47 980. O 05:00 poszła w górę: M15 05:00 z 47 906,3 do 48 409,0 na 1 523 BTC, M15 05:15 do 48 784,9 i stop 48 477,43 padł o 05:16 (MAE 1,51R). O 05:45 cena 48 660,0 jest wciąż 0,30R nad stopem, więc to nie był krótki knot, tylko wybicie w górę. Świeca Crypto.com 05:15 (szczyt 48 759,0) potwierdza ruch.

| bot | prowadzenie | wyjście | wynik netto | USDT | konto | suma R netto od startu (opis) |
|---|---|---|---|---|---|---|
| a | cel 4R, bez TP1 | stop 05:16 | −1,14R | −98,77 | 477,88 | −3,81R (N 7) |
| b | TP1 2R (nie padł), stop początkowy | stop 05:16 | −1,14R | −154,16 | 745,86 | +0,01R (N 7) |
| b2 | TP1 2R (nie padł) + trailing | stop 05:16 | −1,14R | −133,50 | 645,90 | −0,81R (N 8) |
| c | TP1 1R (nie padł) + trailing | stop 05:16 | −1,14R | −137,16 | 663,64 | −1,81R (N 8) |
| d | cel w przeciwnej strefie | pominięte (`room` 10,0) | — | — | 775,73 | −2,39R (N 2) |

**Czego to uczy** (jedno wspólne wejście, tylko opis)
- To drugie wspólne wejście w ciągu trzech dni, które leży wewnątrz przeciwnej strefy: 27.12 long w strefie podaży, dziś short w strefie popytu. Oba skończyły się stopem (−1,22R i −1,14R netto na a, b, b2) i oba miały `room` 10,0. Przyczyna jest w kodzie: `engine.py` (linia 131) liczy dla shorta tylko strefy popytu z górnym brzegiem pod ceną wejścia, a tu było 47 975,8 > 47 870,1, więc bot widział „brak oporu”. d odpadł z tego samego powodu, jego brak straty to nie ocena wejścia. Pozostałe 5 wejść a to łącznie −1,45R netto (−0,29R średnio, wliczając trzy wyjścia nadzorcy), więc ta próbka nie odróżnia się jeszcze od szumu.
- Ocena B nie wynikała z jakości wejścia. Według `grade` w `engine.py` 3 punkty to: okrągła liczba 48 000 (0,27% od ceny), funding ≥ 0 przy shorcie (zapis 0,0) i punkt za cel ≥ 3R, który a, b, b2 i c dostają przy każdym wejściu; skoku wolumenu nie było. Różnica 15% zamiast 10% ryzyka kosztowała a dziś ok. 33 USDT więcej (98,77 zamiast ok. 66). Dla a średnia R netto wg oceny to C +0,10R (N 3), B −0,96R (N 3), A −1,22R (N 1); kolejność odwrotna niż ocena, ale przy takim N to szum.
- Nadzorca nie miał tu okazji do wyjścia z Węża pkt 8: H1 04:00 zamknęła się o 05:00 na 47 906,3 (pod szczytami H1 48 349,1 i 48 429,0), czyli bez CHoCH H1 przeciw shortowi, a stop padł 16 minut później. Interwencje nadzorcy bez zmian: N 3.
- Dane doradcze: delta przeciw pozycji w 4 z 6 kwadransów, ostatnie cztery z rzędu (−24,8%, −6,2%, −16,9%, −31,9% na 1 523 BTC); OI 37 548 → 36 995 (−553 BTC, −1,5%) przy wybiciu w górę, czyli raczej zamykanie shortów niż nowe longi; funding 0,0. Ostrzeżenie przyszło w kwadransie, w którym padł stop. Wyłącznie doradcze, bez testu na historii.
- Bot e (epoka 3, nie jest nadzorowany, bez poleceń): na tej samej strefie popytu ma otwarty long z 28.12 08:15 po 47 998,9 (stop 47 180,13, cel 55 342,75 = 8,97R). Po 45,6 h MFE 1,58R (29.12 01:11), MAE 0,40R, teraz ok. +0,75R (48 610). Ta sama strefa, dwa kierunki, dwa różne wyniki; to opis jednego przypadku, bo e ma inne wejście, stop 1% i inny cel.
- Obserwacja danych: pole `close` w advice e (wiersz 05:30, świeca 05:15) pokazuje 48 386,2, a świeca M15 05:15 w panelu zamknęła się na 48 687,5 (Crypto.com 48 664,5). Przyczyny nie sprawdzałem; to pole doradcze i nie wpływa na stan botów (stop padł naprawdę, cena z Crypto.com 48 564,6 o 05:53 zgodna z panelem).

**Co można sprawdzić (jedna hipoteza, ta sama co 27.12, teraz z drugim punktem)**
- Hipoteza: wejścia CHoCH, w których cena wejścia leży wewnątrz aktywnej przeciwnej strefy (long w strefie podaży, short w strefie popytu), mają niższą średnią R netto niż wejścia z realnym miejscem do przeciwnej strefy (`room` ≥ 2R).
- Uzasadnienie: dwa takie wejścia, oba stop (27.12 long w podaży, 30.12 short w popycie, w tym drugim strefa wytrzymała dołek 16,9 USD nad brzegiem). Dwa przypadki to nadal za mało na wniosek.
- Jak sprawdzić: bez zmian względem wpisu z 27.12 (cecha `in_opp` w `engine.py` i `touch.py`, 560 wyzwoleń CHoCH i 751 dotknięć, osobno obie połowy roku, błąd standardowy, brać pod uwagę tylko przy tym samym znaku w obu połowach i różnicy ponad dwa błędy; test wymaga uzupełnienia rocznych danych badawczych). Dodatkowo przy tym samym teście można rozbić wyniki wg oceny A/B/C, żeby sprawdzić, czy punkt za cel ≥ 3R (stały dla a–c) nie zaciera różnic między ocenami. Kodu i konfiguracji nie zmieniam.

**Pewność:** N = 1 wspólne wejście (cztery boty to ta sama pozycja), łącznie z `in_opp` N 2 (oba stop); interwencje nadzorcy N 3; boty a–d po 2–8 transakcji; bot e epoka 3 N 8 zamkniętych plus jedna otwarta; N < 20. Nic z tego nie mówi jeszcze o skuteczności żadnego wariantu ani o zmianie zasad.

## 2027-01-01 (wieczór): long 01.01 17:15, wspólny dla a, b, b2, c (stop 20:54 UTC)

**Co się stało.** Zwykłymi słowami: cena zrobiła na H1 14:00 gwałtowny wyrzut w dół (dołek 48 562,4, 4 396 BTC) i w tej samej godzinie wróciła do 48 927,6. To utworzyło strefę popytu H1 48 562,4–48 927,6. O 17:15 a, b, b2 i c kupiły long po 49 313,5 (CHoCH M15, impulsowa świeca, wolumen 1,74× MA20, trend H4 zgodny, ocena B, ryzyko 15% konta, 40×). Stop 48 810,64 leżał 1,02% niżej (1R = 502,86 USD), 0,1% pod dołkiem świecy dotykającej 48 859,5, czyli wewnątrz strefy.
- Cena poszła w górę tylko o 55 USD (MFE 0,11R, M15 17:15), potem przez 3,5 h schodziła i wracała na 48 930–49 150. O 20:45 M15 zeszła do 48 658,9 i o 20:54 padł stop (−1,00R brutto, −1,18R netto).
- To nie był krótki knot: M15 21:00 zeszła do 48 304,5 (pod dalszy brzeg strefy), 21:15 do 47 666,0, 21:30 do 47 407,4, czyli 1 403 USD (2,8R) pod naszym stopem. O 21:51 cena 47 635,2. Bez stopu strata byłaby ponad dwa razy większa.
- Przeciwna strefa podaży H1 49 626,9–51 714,2 leżała tylko 313,4 USD (0,62R) nad wejściem, więc do celu 4R (51 324,94) cena musiałaby przejść przez całą strefę. Bot d pominął to wejście (`pominięte_miejsce`, `room_r` 0,6, wymóg ≥ 2,0R).

| bot | prowadzenie | wyjście | wynik netto | USDT | konto | suma R netto od startu (opis) |
|---|---|---|---|---|---|---|
| a | cel 4R, bez TP1 | stop 20:54 | −1,18R | −84,33 | 393,54 | −4,99R (N 8) |
| b | TP1 2R (nie padł), stop początkowy | stop 20:54 | −1,18R | −131,63 | 614,23 | −1,17R (N 8) |
| b2 | TP1 2R (nie padł) + trailing | stop 20:54 | −1,18R | −113,99 | 531,91 | −1,98R (N 9) |
| c | TP1 1R (nie padł) + trailing | stop 20:54 | −1,18R | −117,12 | 546,52 | −2,98R (N 9) |
| d | cel w przeciwnej strefie | pominięte (`room_r` 0,6) | — | — | 775,73 | −2,38R (N 2) |

**Czego to uczy** (jedno wspólne wejście, tylko opis)
- Wszystkie cztery warianty wyszły tak samo, bo przy MFE 0,11R ani TP1 1R (49 816,36, zabrakło 447 USD), ani TP1 2R (50 319,22) nie miały szansy zadziałać. Różnice między wariantami powstają tylko na wejściach, które dochodzą do 1–2R: b − a to +3,82R, a całość pochodzi z czterech wejść z MFE ≥ 2R (na pozostałych czterech wyniki są identyczne).
- Nadzorca nie miał okazji do wyjścia z Węża pkt 8. Przed stopem nie było zamkniętej świecy H1 przeciw pozycji (zamknięcia 17:00 49 182,1, 18:00 48 989,6, 19:00 49 070,0); H1 20:00 zamknęła się o 21:00 na 48 837,9 (pod dołkiem 48 859,5), 6 minut po stopie. Interwencje nadzorcy bez zmian: N 3.
- Szerszy stop by nie pomógł. Stop 1,5% za dalszym brzegiem strefy (47 834,0) też by padł (dołek 47 407,4), tylko wejście byłoby mniejsze. Wynik to pęknięcie całej strefy, a nie za ciasny bufor; to jeden punkt przeciw prostemu wnioskowi „szerszy bufor ratuje”, ale nie test hipotezy z 20.12 (ta dotyczy średniej z 560 wyzwoleń).
- Filtr miejsca z d (cel w przeciwnej strefie co najmniej 2R, a gdy strefy brak w zasięgu `room_r` 10,0, też pominięcie) ma za sobą 7 pominięć. Na 6 wspólnych wejściach pominiętych przez d bot a zrobił ΣR −2,61R (średnio −0,44R; w tym trzy wyjścia nadzorcy +1,41R, −0,58R, +0,10R i trzy stopy −1,22R, −1,14R, −1,18R). Na 2 wejściach wziętych przez d (19.12 21:15 i 20.12 06:15, oba stopy) ΣR −2,38R (średnio −1,19R). Czyli d ma lepszą sumę (−2,38R) niż a (−4,99R), ale różnica 2,61R to dokładnie wynik wejść, które d pominął; na wejściach, które d wziął, wynik na transakcję jest gorszy (−1,19R wobec −0,44R), więc filtr nie wybrał lepszych, tylko ograniczył liczbę transakcji.
- Dane doradcze: delta przeciw pozycji w 9 z 14 kwadransów (pierwsze cztery z rzędu −29,4%, −5,4%, −31,4%, −45,0%), OI 37 345 → 37 048 (−0,8%), funding ≈ 0. Ostatnie dwa kwadranse (−16,3%, −18,8%) były umiarkowane i nie odróżniały się od kwadransów 17:30–18:15 (od −5,4% do −45,0%), po których cena jeszcze wracała; po zamknięciu pozycji dane doradcze nie są zapisywane (M15 21:00–21:30 bez danych). Wyłącznie doradcze, bez testu na historii.
- Bot e (epoka 3, nie jest nadzorowany, bez poleceń): od dziś wyłączony w tym repo (`enabled: false`, commit 7083b80: „bo od 1.01.2027 pracuje na serwerze, repo sprezyna-btc-3d”). W `state.json` z `swingbot-data` został ostatni stan z 21:08: otwarty long z 15:15 po 49 009,7 (stop 48 076,78, cel 49 626,9, MAE 0,72R). Cena zeszła w M15 21:15 do 47 666,0, czyli pod ten stop, ale zamknięcia w tym repo nie ma i nie będzie; to opis, wynik policzy serwer, jeśli tam prowadzi tego longa.

**Co można sprawdzić (jedna hipoteza, zapisana przed testem; osobna od hipotezy `in_opp` z 27.12 i 30.12)**
- Hipoteza: wejścia CHoCH spełniające warunek miejsca z bota d (`room` w przedziale [2R, 10R)) nie mają wyższej średniej R netto niż pozostałe wejścia CHoCH; przewaga d w wyniku (jeśli się pojawi) wynika z mniejszej liczby transakcji, a nie z lepszego wyboru.
- Uzasadnienie: w a na 8 wejściach `room` [2R, 10R) to N 2 (−1,19R średnio), poza przedziałem N 6 (−0,44R średnio); dziś trzeci stop z rzędu (a, b, b2) na wspólnym wejściu; d pominął łącznie 7 wejść: 4 z `room` < 2R (1,7R, 0,2R, 0,9R, 0,6R) i 3 z `room` 10,0 (brak strefy w zasięgu; dwa z nich to wejścia `in_opp` z wpisów 27.12 i 30.12, gdzie `room` jest liczony błędnie).
- Jak sprawdzić: w `engine.py` i `replay.py` policzyć dla 560 wyzwoleń CHoCH średnią R netto i błąd standardowy w grupach `room` < 1R, 1–2R, [2R, 10R), 10R (wejścia `in_opp` oznaczyć osobno, bo ich `room` 10,0 bywa błędne), osobno pierwszą i drugą połowę roku; brać pod uwagę tylko, jeśli znak różnicy [2R, 10R) wobec reszty jest ten sam w obu połowach i różnica przekracza dwa błędy. Kodu i konfiguracji nie zmieniam.

**Pewność:** N = 1 wspólne wejście (cztery boty to ta sama pozycja), a–d po 2–9 transakcji, porównanie filtra d: N 6 pominiętych wobec N 2 wziętych; interwencje nadzorcy N 3; N < 20. Nic z tego nie mówi jeszcze o skuteczności żadnego wariantu ani o zmianie zasad.
