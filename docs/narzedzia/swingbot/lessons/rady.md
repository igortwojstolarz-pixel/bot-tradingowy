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
