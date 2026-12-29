// Testy zachowania GoldGrid.mq5 na sztucznych cenach: limity, restart, odrzucone zlecenia itd.
#include "mt5sim.hpp"
#include "ea.hpp"

static int fails = 0, checks = 0;
#define CHECK(c) do { checks++; if (!(c)) { fails++; printf("BŁĄD linia %d: %s\n", __LINE__, #c); } } while (0)
static const mlong WED = 1704844800 + 10 * 3600;  // środa 2024-01-10 10:00

// 500 dni świec H1 ze stałym trendem, na końcu cena 2000
static void fresh(double capital = 100000, int trend = 1) {
  S = Sim(); SER.clear(); IND.clear(); S.balance = capital;
  int n = 500 * 24;
  for (int i = 0; i < n; i++) {
    double c = 2000 - trend * (n - 1 - i) * 0.05;
    S.bars.push_back({WED - (mlong)(n - i) * 3600, c, c + 2, c - 2, c});
  }
  S.now = WED; S.tick.bid = 2000; S.tick.ask = 2000 + S.spread;
}
static void step(double bid, int sec = 1, bool cont = true) { S.now += sec; moveTo(bid, cont); OnTick(); }
static void go(double to, double inc = 0.5) {
  double b = S.tick.bid; int n = (int)std::ceil(std::fabs(to - b) / inc);
  for (int i = 1; i <= n; i++) step(b + (to - b) * i / n, 15);
}
static double sumLot() { double v = 0; for (auto &p : S.pos) v += p.vol; return v; }
static bool sameStops() { for (auto &p : S.pos) if (p.sl != S.pos[0].sl || std::fabs(p.tp - S.pos[0].tp) > 0.5 || p.sl <= 0 || p.tp <= 0) return false; return true; }

int main() {
  // odmowy startu
  fresh(); S.tester = 0; S.tradeMode = ACCOUNT_TRADE_MODE_REAL; CHECK(OnInit() == INIT_FAILED);
  InpDemoOnly = false; CHECK(OnInit() == INIT_SUCCEEDED); InpDemoOnly = true;
  fresh(); S.marginMode = ACCOUNT_MARGIN_MODE_RETAIL_NETTING; CHECK(OnInit() == INIT_FAILED);
  fresh(); S.symbol = "EURUSD"; CHECK(OnInit() == INIT_FAILED);
  fresh(); S.symbol = "gold.pro"; CHECK(OnInit() == INIT_SUCCEEDED);
  fresh(); InpLevels = 0; CHECK(OnInit() == INIT_PARAMETERS_INCORRECT); InpLevels = 4;

  // krok = 3 x ATR(4) = 12 USD; pełna siatka i stop: strata nie większa niż 1% (plus poślizg)
  for (int tr : {1, -1}) {
    fresh(100000, tr); CHECK(OnInit() == INIT_SUCCEEDED); step(2000);
    CHECK(S.pos.size() == 1 && S.pos[0].type == (tr > 0 ? 0 : 1) && S.pos[0].sl > 0 && S.pos[0].tp > 0);
    double lot = S.pos[0].vol, first = S.pos[0].open;
    go(first - tr * 11); CHECK(S.pos.size() == 1);
    go(first - tr * 13); CHECK(S.pos.size() == 2);
    go(first - tr * 40); CHECK(S.pos.size() == 4); CHECK(sameStops()); CHECK(std::fabs(sumLot() - 4 * lot) < 1e-9);
    CHECK(std::fabs(std::fabs(first - S.pos[0].sl) - 48) < 0.02);
    go(first - tr * 47); CHECK(S.pos.size() == 4);
    go(first - tr * 49.5); CHECK(S.pos.empty());
    double loss = 100000 - S.balance; CHECK(loss > 800 && loss < 1030);
    size_t d = S.deals.size(); for (int i = 0; i < 200; i++) step(S.tick.bid, 60);
    CHECK(S.deals.size() == d);  // przerwa po stopie
    for (int i = 0; i < 60; i++) step(S.tick.bid, 60); CHECK(S.deals.size() > d);
  }

  // cel zamyka cały koszyk z zyskiem
  fresh(); OnInit(); step(2000); go(1975); CHECK(S.pos.size() == 3);
  { double avg = 0; for (auto &p : S.pos) avg += p.open / 3; mlong last = S.pos.back().ticket; go(avg + 12.5, 0.2); bool old = false; for (auto &p : S.pos) old |= p.ticket <= last; CHECK(!old); CHECK(S.balance > 100000); }

  // restart w trakcie: z zapisem stanu i bez niego
  for (int wipe = 0; wipe < 2; wipe++) {
    fresh(); S.tester = 0; OnInit(); step(2000); go(1986); CHECK(S.pos.size() == 2); double sl = S.pos[0].sl;
    OnDeinit(0); if (wipe) S.gv.clear(); OnInit(); for (int i = 0; i < 30; i++) step(1986, 5);
    CHECK(S.pos.size() == 2 && std::fabs(S.pos[0].sl - sl) < 0.05 && sameStops());
    go(1974); CHECK(S.pos.size() == 3);
  }

  // ręczne zamknięcie jednej pozycji zamyka resztę koszyka
  fresh(); OnInit(); step(2000); go(1975); closePos(1, S.tick.bid, 0); step(1975); CHECK(S.pos.empty());

  // odrzucone zlecenia: bez zalewania brokera; po powrocie działa dalej
  fresh(); S.rejectOrders = true; OnInit(); for (int i = 0; i < 600; i++) step(2000); CHECK(S.pos.empty() && S.orders <= 11);
  S.rejectOrders = false; for (int i = 0; i < 70; i++) step(2000); CHECK(S.pos.size() == 1);
  S.rejectModify = true; go(1975); CHECK(S.pos.size() == 3); CHECK(S.pos[0].sl > 0 && S.pos[2].sl > 0);
  S.rejectModify = false; for (int i = 0; i < 10; i++) step(1975); CHECK(sameStops());

  // nowa pozycja widoczna z opóźnieniem nie powoduje drugiego zlecenia
  fresh(); OnInit(); S.hideSec = 5; step(2000); for (int i = 0; i < 12; i++) step(2000); CHECK(S.pos.size() == 1);
  for (int i = 0; i < 30; i++) step(1987); CHECK(S.pos.size() == 2);

  // stop dalej niż o jeden odstęp: mimo to nie więcej pozycji niż InpLevels
  fresh(); InpStopSteps = 3; OnInit(); step(2000); go(1935); CHECK(S.pos.size() == 4); InpStopSteps = 1;

  // luka przez kilka poziomów nie przekracza limitu pozycji ani ryzyka
  fresh(); OnInit(); step(2000); step(1960, 1, false); for (int i = 0; i < 20; i++) step(1960, 11); CHECK(S.pos.size() <= 4); go(1940); CHECK(S.balance > 100000 - 1030);

  // za mały kapitał: brak transakcji i jeden komunikat
  fresh(500); OnInit(); for (int i = 0; i < 300; i++) step(2000, 60); CHECK(S.deals.empty()); CHECK(S.log.size() == 1);

  // za duży spread, pauza, godziny
  fresh(); S.spread = 1.5; OnInit(); for (int i = 0; i < 100; i++) step(2000, 60); CHECK(S.pos.empty());
  fresh(); OnInit(); OnChartEvent(CHARTEVENT_OBJECT_CLICK, 0, 0, "GoldGrid_pause"); for (int i = 0; i < 100; i++) step(2000, 60); CHECK(S.pos.empty());
  OnChartEvent(CHARTEVENT_OBJECT_CLICK, 0, 0, "GoldGrid_pause"); for (int i = 0; i < 3; i++) step(2000, 60); CHECK(S.pos.size() == 1);
  OnChartEvent(CHARTEVENT_OBJECT_CLICK, 0, 0, "GoldGrid_close"); CHECK(S.pos.empty()); for (int i = 0; i < 100; i++) step(2000, 60); CHECK(S.pos.empty());
  fresh(); S.now += 13 * 3600; OnInit(); for (int i = 0; i < 30; i++) step(2000, 60); CHECK(S.pos.empty());

  // piątek 21:00: wszystko zamknięte, do poniedziałku nic nowego
  fresh(); OnInit(); step(2000); S.now += 2 * 86400 + 10 * 3600 + 1800; step(2000); CHECK(S.pos.size() == 1);
  step(2000, 1800); CHECK(S.pos.empty()); for (int i = 0; i < 52; i++) step(2000, 3600); CHECK(S.pos.empty());
  step(2000, 3600); CHECK(S.pos.size() == 1);

  // limit spadku kapitału: zamknięcie, blokada przeżywa restart, wznowienie przyciskiem
  fresh(); S.tester = 0; OnInit(); step(2000); S.balance -= 21000; step(2000, 5); step(2000, 5); CHECK(S.pos.empty() && Halted());
  OnDeinit(0); OnInit(); for (int i = 0; i < 5; i++) step(2000, 86400); CHECK(S.pos.empty() && Halted());
  S.now = WED + 7 * 86400; OnChartEvent(CHARTEVENT_OBJECT_CLICK, 0, 0, "GoldGrid_pause"); CHECK(!Halted()); step(2000, 60); step(2000, 60); CHECK(S.pos.size() == 1);

  // dzienny limit: stop do końca dnia, następnego dnia wraca
  fresh(); OnInit(); step(2000); S.balance -= 3500; step(2000, 5); step(2000, 5); CHECK(S.pos.empty() && !Halted());
  for (int i = 0; i < 10; i++) step(2000, 3600); CHECK(S.pos.empty()); for (int i = 0; i < 8; i++) step(2000, 3600); CHECK(S.pos.size() == 1);

  // wypłata z konta to nie strata, nawet gdy tick przyjdzie przed informacją o wypłacie
  fresh(); OnInit(); step(2000); S.balance -= 40000; step(2000, 1); addDeal({0, DEAL_TYPE_BALANCE, 0, -40000, 0, "", 0, 0});
  for (int i = 0; i < 20; i++) step(2000, 5); CHECK(S.pos.size() == 1 && !Halted());

  // cudze pozycje (inny numer magiczny) nietknięte
  fresh(); OnInit(); S.pos.push_back({999, 0, 0.1, 2000, 0, 0, 0, 7, "", 0}); S.nextTicket = 1000; step(2000); CHECK(S.pos.size() == 2);
  OnChartEvent(CHARTEVENT_OBJECT_CLICK, 0, 0, "GoldGrid_close"); CHECK(S.pos.size() == 1 && S.pos[0].magic == 7 && S.pos[0].sl == 0);

  // oba kierunki: dwa niezależne koszyki
  fresh(); InpDirection = GRID_BOTH; OnInit(); step(2000); CHECK(S.pos.size() == 2 && S.pos[0].type != S.pos[1].type); InpDirection = GRID_TREND;

  printf("%d sprawdzeń, błędów: %d\n", checks, fails);
  return fails ? 1 : 0;
}
