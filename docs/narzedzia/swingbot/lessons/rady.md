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
