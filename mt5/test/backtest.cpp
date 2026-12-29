// Backtest GoldGrid.mq5 na świecach CSV (t_s,o,h,l,c w UTC).
// Użycie: backtest dane.csv sekundy_swiecy kapital [--equity plik.csv] [--rozgrzewka wczesniejsze.csv] [Parametr=wartosc ...] [spread=0.3]
#include "mt5sim.hpp"
#include "ea.hpp"

int main(int argc, char **argv) {
  if (argc < 4) return 1;
  int tf = atoi(argv[2]); S.balance = atof(argv[3]); double start = S.balance;
  const char *eqFile = nullptr, *warmFile = nullptr;
  for (int i = 4; i < argc; i++) {
    if (!strcmp(argv[i], "--equity")) { eqFile = argv[++i]; continue; }
    if (!strcmp(argv[i], "--rozgrzewka")) { warmFile = argv[++i]; continue; }
    string a = argv[i]; size_t e = a.find('='); string k = a.substr(0, e); double v = atof(a.c_str() + e + 1);
    if (k == "spread") S.spread = v; else if (k == "swap") S.longSwapYear = v; else if (k == "slip") S.slSlip = v;
    else if (k == "leverage") S.leverage = v;
    else if (!SetParam(k, v)) { fprintf(stderr, "nieznany parametr %s\n", k.c_str()); return 1; }
  }
  auto load = [](const char *name) {
    std::vector<Bar> v; Bar b; FILE *f = fopen(name, "r"); if (!f) { perror(name); exit(1); }
    while (fscanf(f, "%ld,%lf,%lf,%lf,%lf", &b.t, &b.o, &b.h, &b.l, &b.c) == 5) { b.t += 7200; v.push_back(b); }  // czas serwera = UTC+2
    fclose(f); return v;
  };
  std::vector<Bar> data = load(argv[1]);
  // wcześniejsza historia zasila tylko wskaźniki, bot na niej nie handluje
  if (warmFile) for (auto &x : load(warmFile)) if (x.t < data[0].t) S.bars.push_back(x);
  S.bars.insert(S.bars.end(), data.begin(), data.end());
  FILE *eq = eqFile ? fopen(eqFile, "w") : nullptr;
  S.now = data[0].t; S.tick.bid = data[0].o; S.tick.ask = data[0].o + S.spread;
  if (OnInit() != INIT_SUCCEEDED) { for (auto &l : S.log) puts(l.c_str()); return 1; }
  double peak = start, dd = 0, ddMoney = 0; mlong day = -1; int maxPos = 0;
  for (auto &x : data) {
    playBar(x, tf, [&] {
      OnTick(); double e = S.equity(); maxPos = std::max(maxPos, (int)S.pos.size());
      if (e > peak) peak = e;
      ddMoney = std::max(ddMoney, peak - e); dd = std::max(dd, (peak - e) / peak * 100);
    });
    if (eq && x.t / 86400 != day) { day = x.t / 86400; fprintf(eq, "%lld,%.2f,%.2f\n", x.t, S.equity(), x.c); }
  }
  for (size_t i = S.pos.size(); i-- > 0;) closePos(i, S.pos[i].type == 0 ? S.tick.bid : S.tick.ask, DEAL_REASON_EXPERT);
  double gp = 0, gl = 0; int n = 0, w = 0, sl = 0;
  for (auto &d : S.deals) if (d.reason != DEAL_REASON_EXPERT || d.profit != 0) { n++; if (d.profit > 0) { gp += d.profit; w++; } else gl -= d.profit; if (d.reason == DEAL_REASON_SL) sl++; }
  double yrs = (data.back().t - data[0].t) / 86400.0 / 365.25;
  printf("zysk %+8.1f%%  rocznie %+6.1f%%  maxDD %5.1f%%  PF %.3f  transakcji %5d  trafnosc %4.1f%%  stopow %4d  poz.max %d  odrzucone %d  stop_bota %d\n",
         (S.balance / start - 1) * 100, (S.balance > 0 ? (std::pow(S.balance / start, 1 / yrs) - 1) * 100 : -100), dd, gl > 0 ? gp / gl : 0, n, n ? 100.0 * w / n : 0, sl, maxPos, S.rejects, (int)Halted());
  if (eq) fclose(eq);
}
