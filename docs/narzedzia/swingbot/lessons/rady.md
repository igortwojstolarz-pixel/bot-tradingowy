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
