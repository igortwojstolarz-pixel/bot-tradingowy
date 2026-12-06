# bot-tradingowy

Autonomiczny bot do daytradingu altów na perpach USDT na **Bitget**, oparty na
[Freqtrade](https://www.freqtrade.io) (panel FreqUI, powiadomienia w Telegramie).

> **Status: tryb testowy (dry-run).** Bot nie ma kluczy API i nie handluje prawdziwymi
> pieniędzmi. Przejście na prawdziwy kapitał tylko po backteście, min. 4–8 tygodniach
> dry-runu i świadomej decyzji właściciela. To nie jest porada inwestycyjna:
> bot może stracić cały kapitał.

## Strategia `AltyTydzien`

Plik: [`user_data/strategies/AltyTydzien.py`](user_data/strategies/AltyTydzien.py)

1. **Czy grać** – analiza raz dziennie o 07:00 UTC (08:00 czasu polskiego zimą), tylko pon–pt.
   Kierunek z ceny BTC względem otwarcia tygodnia; BTC musi być min. 1% od otwarcia.
2. **Wybór par** – perpy USDT z obrotem 24 h ≥ 5 mln USDT i ≥ 61 dniami historii, bez BTC, ETH,
   stablecoinów i złota, bez par z poprzedniej analizy. Ranking z trzech miar: pozycja w zakresie
   20 dni, odległość od EMA20 D1 w ATR, wynik 30 dni względem BTC. Grane 3 najlepsze.
3. **Wejście i wyjście** – po rynku; stop za ostatnim fraktalem H1 + 0,5 ATR H1 (1–2,5 ATR H1),
   wystawiony na giełdzie; bez celu, zamknięcie po 48 h.
4. **Wielkość pozycji** – ryzyko analizy 2% kapitału × mnożnik zmienności BTC (0,5–2), po równo
   na 3 pary. Dźwignia maks. 3x, margines izolowany.
5. **Bezpiecznik** – spadek kapitału o 40% od szczytu zatrzymuje nowe wejścia do ręcznego
   odblokowania.

## Struktura

| Ścieżka | Co to jest |
| --- | --- |
| `user_data/config.json` | konfiguracja wspólna: Bitget futures, dry-run 100 USDT, lista par |
| `user_data/config.backtest.json` | nakładka do backtestu (stała lista par) |
| `user_data/config.private.example.json` | wzór pliku z sekretami (tylko na serwerze, nigdy w repo) |
| `scripts/make_pairlist.py` | lista płynnych perpów Bitget do backtestu |
| `tests/` | testy logiki na sztucznych danych (w tym brak zaglądania w przyszłość) i pełny backtest offline na sztucznych danych |
| `.github/workflows/backtest.yml` | backtest na danych Bitget uruchamiany z zakładki Actions |
| `docker-compose.yml` | uruchomienie bota na serwerze |

## Backtest

Zakładka **Actions → backtest → Run workflow**. Wynik: podsumowanie w widoku uruchomienia
i pliki do pobrania („wyniki-backtestu”).

Ograniczenia: lista par to pary płynne dziś (wynik zawyżony), poślizg nie jest modelowany,
opłata domyślnie 0,06% za stronę, funding liczony z danych Bitget.

## Uruchomienie na serwerze (dopiero po zatwierdzeniu backtestu)

```bash
git clone <adres repo> && cd bot-tradingowy
cp user_data/config.private.example.json user_data/config.private.json   # uzupełnij sekrety
docker compose up -d
```

Panel FreqUI działa tylko lokalnie na serwerze; otwierasz go przez tunel SSH:
`ssh -L 8080:127.0.0.1:8080 uzytkownik@serwer`, potem http://localhost:8080.

## Zasady bezpieczeństwa

- Klucz API Bitget: tylko handel futures, **bez wypłat**, z blokadą na IP serwera, najlepiej na
  osobnym subkoncie z samym kapitałem bota.
- Sekrety tylko w `user_data/config.private.json` na serwerze (plik jest w `.gitignore`).
- Zmiany reguł strategii tylko przez pull request i po backteście.
