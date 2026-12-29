# GoldGrid: grid bot na złoto (MetaTrader 5)

Siatka zleceń na XAUUSD z twardym stopem całego koszyka. Bez martyngalu: każdy poziom ma ten sam lot.
Domyślnie działa **tylko na koncie demo**.

> **Najpierw przeczytaj wyniki.** Na 11 latach danych bot nie ma stałej przewagi: tracił w latach 2015–2023,
> a zarabiał w hossie 2023–2026. To narzędzie do testów na demo, nie sprawdzony sposób na zarobek
> i nie porada inwestycyjna.

## Instalacja (ok. 5 minut)

1. W MT5 załóż konto demo: **Plik → Otwórz rachunek**. Typ **hedging**, kapitał **100 000 USD**, dźwignia 1:100.
2. Pobierz [`GoldGrid.ex5`](GoldGrid.ex5) (gotowy) albo [`GoldGrid.mq5`](GoldGrid.mq5) (kod, kompilacja klawiszem F7 w MetaEditorze).
3. W MT5: **Plik → Otwórz folder danych**, wrzuć plik do `MQL5/Experts`.
4. W oknie **Nawigator** kliknij prawym na *Expert Advisors* → **Odśwież**.
5. Otwórz wykres XAUUSD (u części brokerów GOLD), interwał dowolny, i przeciągnij na niego **GoldGrid**.
6. W zakładce *Ogólne* zaznacz **Zezwalaj na handel algorytmiczny**, potem włącz przycisk **Algo Trading** na górze.

W lewym górnym rogu wykresu pojawi się panel ze stanem bota i przyciskami **PAUZA** i **ZAMKNIJ WSZYSTKO**.
MT5 musi być włączony (komputer albo VPS). Gdy się wyłączy, SL i TP dalej działają u brokera, ale bot nie dokłada poziomów.

Zanim włączysz go na demo, możesz go sprawdzić w testerze: **Ctrl+R**, ekspert GoldGrid, symbol XAUUSD, H1,
modelowanie *Każdy tick na podstawie rzeczywistych ticków*, depozyt 100 000.

## Jak działa

1. **Kierunek**: cena zamknięcia D1 nad EMA200 = tylko kupno, pod = tylko sprzedaż.
2. **Siatka**: pierwsza pozycja od razu, kolejne co 3 × ATR(24) z H1 przeciw pozycji, najwyżej 4 poziomy.
3. **Cel**: cały koszyk zamyka się odstęp siatki powyżej średniej ceny (przy sprzedaży poniżej).
4. **Stop**: odstęp za ostatnim poziomem, wspólny dla koszyka, ustawiony na serwerze brokera.
5. **Lot**: liczony tak, żeby pełny koszyk na stopie kosztował 1% kapitału. Luka cenowa może dać większą stratę.
6. **Limity**: dzienna strata 3% = koniec na dziś; spadek 20% od szczytu = bot staje, aż klikniesz **WZNÓW**.
7. W piątek o 21:00 czasu serwera zamyka wszystko. Po stopie robi 4 godziny przerwy.

Gdy trend się odwróci, stary koszyk może jeszcze trwać obok nowego, więc naraz ryzykowane jest do 2% kapitału.
Zamknięcie ręcznie jednej pozycji zamyka cały koszyk.

## Ile kapitału

Przy zmienności z 2026 pełny koszyk najmniejszych lotów (0,01) ryzykuje **ok. 400–1000 USD**. Jeśli to więcej niż ustawione
ryzyko, bot nie otwiera pozycji i pisze o tym na panelu.

| Ryzyko koszyka | Kapitał, przy którym bot handluje regularnie |
| --- | --- |
| 1% (domyślne) | ok. 60 000–100 000 USD |
| 2% | ok. 30 000–50 000 USD |

Przy mniejszym koncie zostaje rachunek centowy albo mikrokontrakt (inna wielkość kontraktu jest uwzględniana sama).

## Wyniki na historii

Ustawienia domyślne, 100 000 USD, spread 0,30 USD, poślizg stopa 0,10 USD, swap od kupna 6% rocznie:

| Okres | Dane | Zysk | Rocznie | Największy spadek | Transakcje | Zmiana ceny złota |
| --- | --- | --- | --- | --- | --- | --- |
| 04.2015 – 11.2020 | XAUUSD M15 | **−7,4%** | −1,4% | 15,3% | 1658 | +60% |
| 11.2020 – 09.2023 | XAUUSD M5 | **−2,6%** | −0,9% | 4,7% | 871 | +2% |
| 09.2023 – 11.2026 | PAXG, od 2026 XAUUSDT, M5 | **+10,5%** | +3,1% | 2,3% | 810 | +91% |

- Sprawdzono ok. 120 zestawów ustawień. **Żaden** nie zarobił w obu pierwszych okresach przy pełnej historii wskaźników.
  Domyślne wybrano za najmniejsze straty w złych latach. Najlepszy wynik z testera traktuj jako przypadek, nie obietnicę.
- We wszystkich okresach zwykłe trzymanie złota dawało więcej niż bot.
- Test uruchamia ten sam kod bota w symulatorze MT5 (`test/`), a nie w oryginalnym testerze. Ruch wewnątrz świecy jest przybliżony.
  Ostatni okres to tokeny śledzące złoto, nie notowania brokera. Wynik u Twojego brokera będzie inny.

## Najważniejsze ustawienia

| Ustawienie | Domyślnie | Uwagi |
| --- | --- | --- |
| Działaj tylko na koncie demo | tak | na koncie rzeczywistym bot nie wystartuje |
| Maks. strata jednego koszyka | 1% | główne pokrętło ryzyka |
| Kierunek | zgodnie z trendem | także: oba, tylko kupno, tylko sprzedaż |
| Liczba poziomów / odstęp | 4 / 3 × ATR | mniejszy odstęp = więcej transakcji i większy koszt spreadu |
| Maks. spread | 0,80 USD | powyżej nie otwiera pozycji |
| Stały lot | 0 | wpisany lot **wyłącza** liczenie z ryzyka |

Konto rzeczywiste ma sens dopiero po co najmniej 2–3 miesiącach demo z dodatnim wynikiem także poza silnym trendem.

## Dla programisty

```sh
mt5/test/build.sh                 # mq5 -> C++, budowa testów i backtestu
mt5/test/build/scenariusze        # 75 sprawdzeń: limity, restart, odrzucone zlecenia, opóźnienia, luki
python3 mt5/test/pobierz_dane.py  # dane do backtestu (poza repo)
mt5/test/backtest.sh InpRiskPercent=2
```

Workflow `mt5` przy każdej zmianie uruchamia testy, kompiluje bota w MetaEditorze i zapisuje `GoldGrid.ex5`.
