// Mała atrapa terminala MT5: tyle API, ile używa GoldGrid.mq5, plus rachunek typu hedging,
// SL/TP po stronie serwera, spread, poślizg stopów i swap. Służy do testów i backtestu poza MT5.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <vector>

typedef std::string string;
typedef long mlong;  // na Linuksie long ma 64 bity, tak jak w MQL5
typedef unsigned long ulong;
typedef unsigned int uint;
typedef mlong datetime;
typedef int color;

enum ENUM_TIMEFRAMES { PERIOD_M15 = 900, PERIOD_M30 = 1800, PERIOD_H1 = 3600, PERIOD_H4 = 14400, PERIOD_D1 = 86400 };
enum ENUM_ORDER_TYPE { ORDER_TYPE_BUY, ORDER_TYPE_SELL };
enum { POSITION_TYPE_BUY, POSITION_TYPE_SELL };
enum { INIT_SUCCEEDED, INIT_FAILED, INIT_PARAMETERS_INCORRECT };
enum { INVALID_HANDLE = -1, MODE_EMA = 1, PRICE_CLOSE = 1 };
enum { ACCOUNT_LOGIN, ACCOUNT_TRADE_MODE, ACCOUNT_MARGIN_MODE };
enum { ACCOUNT_EQUITY = 10, ACCOUNT_MARGIN_FREE };
enum { ACCOUNT_TRADE_MODE_DEMO, ACCOUNT_TRADE_MODE_CONTEST, ACCOUNT_TRADE_MODE_REAL };
enum { ACCOUNT_MARGIN_MODE_RETAIL_NETTING, ACCOUNT_MARGIN_MODE_EXCHANGE, ACCOUNT_MARGIN_MODE_RETAIL_HEDGING };
enum { MQL_TESTER, MQL_VISUAL_MODE, MQL_TRADE_ALLOWED, TERMINAL_TRADE_ALLOWED };
enum { POSITION_SYMBOL, POSITION_MAGIC, POSITION_TYPE, POSITION_TICKET, POSITION_VOLUME, POSITION_PRICE_OPEN,
       POSITION_SWAP, POSITION_PROFIT, POSITION_SL, POSITION_TP };
enum { SYMBOL_VOLUME_MIN, SYMBOL_VOLUME_MAX, SYMBOL_VOLUME_STEP, SYMBOL_TRADE_TICK_SIZE, SYMBOL_ASK, SYMBOL_BID };
enum { TRADE_RETCODE_REJECT = 10006, TRADE_RETCODE_PLACED = 10008, TRADE_RETCODE_DONE = 10009, TRADE_RETCODE_DONE_PARTIAL = 10010 };
enum { TRADE_TRANSACTION_DEAL_ADD = 6 };
enum { DEAL_TYPE_BUY, DEAL_TYPE_SELL, DEAL_TYPE_BALANCE };
enum { DEAL_REASON_EXPERT = 3, DEAL_REASON_SL = 4, DEAL_REASON_TP = 5 };
enum { DEAL_TYPE, DEAL_PROFIT, DEAL_SYMBOL, DEAL_MAGIC, DEAL_REASON };
enum { STAT_EQUITY_DD, STAT_TRADES, STAT_PROFIT };
enum { OBJ_LABEL, OBJ_BUTTON, OBJ_RECTANGLE_LABEL, OBJPROP_CORNER, OBJPROP_XDISTANCE, OBJPROP_YDISTANCE, OBJPROP_FONTSIZE,
       OBJPROP_SELECTABLE, OBJPROP_FONT, OBJPROP_COLOR, OBJPROP_TEXT, OBJPROP_XSIZE, OBJPROP_YSIZE, OBJPROP_BGCOLOR,
       OBJPROP_BORDER_TYPE, OBJPROP_STATE, CORNER_LEFT_UPPER, BORDER_FLAT, CHARTEVENT_OBJECT_CLICK };
enum { clrWhite, clrSilver, clrOrange, clrGold };

struct MqlTick { double bid = 0, ask = 0; };
struct MqlDateTime { int hour, day_of_week; };
struct MqlTradeTransaction { int type = 0; ulong deal = 0; };
struct MqlTradeRequest {};
struct MqlTradeResult {};

struct Bar { mlong t; double o, h, l, c; };
struct Position { mlong ticket; int type; double vol, open, sl, tp, swap; mlong magic; string comment; mlong time; };
struct Deal { ulong ticket; int type, reason; double profit; mlong magic; string symbol; mlong time, pos; };

struct Sim {
  // ustawienia rachunku i rynku
  string symbol = "XAUUSD";
  double spread = 0.30, slSlip = 0.10, contract = 100, leverage = 100, longSwapYear = 0.06, shortSwapYear = 0;
  double lotMin = 0.01, lotStep = 0.01, lotMax = 100, balance = 10000;
  int tradeMode = ACCOUNT_TRADE_MODE_DEMO, marginMode = ACCOUNT_MARGIN_MODE_RETAIL_HEDGING, tester = 1;
  bool rejectOrders = false, rejectModify = false;
  int hideSec = 0;  // przez tyle sekund nowa pozycja jest niewidoczna (opóźnienie serwera)
  // stan
  std::vector<Bar> bars;
  std::vector<Position> pos;
  std::vector<Deal> deals;
  std::map<string, double> gv;
  std::vector<string> log;
  MqlTick tick;
  mlong now = 0, nextTicket = 1, swapDay = -1;
  int sel = -1, orders = 0, rejects = 0;
  const Deal *dealSel = nullptr;
  bool verbose = false;

  double pnl(const Position &p) const { return (p.type == 0 ? tick.bid - p.open : p.open - tick.ask) * p.vol * contract; }
  double equity() const { double e = balance; for (auto &p : pos) e += pnl(p) + p.swap; return e; }
  double margin() const { double m = 0; for (auto &p : pos) m += p.open * p.vol * contract / leverage; return m; }
};
inline Sim S;

void OnTradeTransaction(const MqlTradeTransaction &, const MqlTradeRequest &, const MqlTradeResult &);
inline void addDeal(Deal d) {
  d.ticket = S.deals.size() + 1; d.time = S.now; S.deals.push_back(d);
  MqlTradeTransaction t; t.type = TRADE_TRANSACTION_DEAL_ADD; t.deal = d.ticket;
  OnTradeTransaction(t, {}, {});
}
inline void closePos(size_t i, double price, int reason) {
  Position p = S.pos[i];
  double pr = (p.type == 0 ? price - p.open : p.open - price) * p.vol * S.contract + p.swap;
  S.balance += pr; S.pos.erase(S.pos.begin() + i);
  addDeal({0, p.type == 0 ? DEAL_TYPE_SELL : DEAL_TYPE_BUY, reason, pr, p.magic, S.symbol, 0, p.ticket});
}
// ruch ceny do nowego bid; continuous = cena przeszła przez wszystkie poziomy po drodze
inline void moveTo(double bid, bool continuous) {
  S.tick.bid = bid; S.tick.ask = bid + S.spread;
  for (size_t i = S.pos.size(); i-- > 0;) {
    if (i >= S.pos.size()) continue;
    const Position &p = S.pos[i];
    double px = p.type == 0 ? S.tick.bid : S.tick.ask, sg = p.type == 0 ? 1 : -1;
    if (p.sl > 0 && (px - p.sl) * sg <= 0) closePos(i, (continuous ? p.sl : px) - sg * S.slSlip, DEAL_REASON_SL);
    else if (p.tp > 0 && (px - p.tp) * sg >= 0) closePos(i, continuous ? p.tp : px, DEAL_REASON_TP);
  }
}
inline void rollSwap() {
  mlong day = S.now / 86400;
  if (S.swapDay < 0) S.swapDay = day;
  for (; S.swapDay < day; S.swapDay++) {
    int dow = (int)((S.swapDay + 4) % 7);  // noc po tym dniu; środa liczona potrójnie
    if (dow == 0 || dow == 6) continue;
    double k = dow == 3 ? 3 : 1;
    for (auto &p : S.pos) p.swap -= k * (p.type == 0 ? S.longSwapYear : S.shortSwapYear) / 365 * p.vol * S.contract * S.tick.bid;
  }
}

// ---- dane i wskaźniki ----
struct Series { int tf; std::vector<Bar> b; size_t cur = 0; };
inline std::map<int, Series> SER;
inline Series &series(int tf) {
  Series &s = SER[tf];
  if (s.b.empty()) {
    s.tf = tf;
    for (auto &x : S.bars) {
      mlong k = x.t / tf * tf;
      if (s.b.empty() || s.b.back().t != k) s.b.push_back({k, x.o, x.h, x.l, x.c});
      else { Bar &y = s.b.back(); y.h = std::max(y.h, x.h); y.l = std::min(y.l, x.l); y.c = x.c; }
    }
  }
  mlong k = S.now / tf * tf;
  while (s.cur < s.b.size() && s.b[s.cur].t < k) s.cur++;
  return s;  // s.cur = bieżąca (niezamknięta) świeca, s.cur-1 = ostatnia zamknięta
}
struct Ind { int kind, tf, period; std::vector<double> v; };
inline std::vector<Ind> IND;
inline int makeInd(int kind, int tf, int period) {
  auto &b = series(tf).b; Ind x{kind, tf, period, std::vector<double>(b.size(), 0)};
  if (kind == 0) {  // ATR jak w MT5: zwykła średnia true range
    std::vector<double> tr(b.size(), 0); double sum = 0;
    for (size_t i = 1; i < b.size(); i++) {
      tr[i] = std::max(b[i].h, b[i - 1].c) - std::min(b[i].l, b[i - 1].c); sum += tr[i];
      if ((int)i > period) sum -= tr[i - period];
      if ((int)i >= period) x.v[i] = sum / period;
    }
  } else {
    double k = 2.0 / (period + 1);
    for (size_t i = 0; i < b.size(); i++) x.v[i] = i ? b[i].c * k + x.v[i - 1] * (1 - k) : b[i].c;
  }
  IND.push_back(x); return (int)IND.size() - 1;
}
inline int iATR(const string &, int tf, int p) { return makeInd(0, tf, p); }
inline int iMA(const string &, int tf, int p, int, int, int) { return makeInd(1, tf, p); }
inline void IndicatorRelease(int) {}
inline int BarsCalculated(int h) { return (int)series(IND[h].tf).cur; }
inline int CopyBuffer(int h, int, int shift, int, double *out) {
  Series &s = series(IND[h].tf); if ((mlong)s.cur - shift < 0) return -1; out[0] = IND[h].v[s.cur - shift]; return 1;
}
inline int CopyClose(const string &, int tf, int shift, int, double *out) {
  Series &s = series(tf); if ((mlong)s.cur - shift < 0) return -1; out[0] = s.b[s.cur - shift].c; return 1;
}

// ---- funkcje MQL5 ----
#define _Symbol (S.symbol)
#define _Digits 2
inline const char *cs(const string &s) { return s.c_str(); }
template <class T> inline T cs(T v) { return v; }
#pragma GCC diagnostic ignored "-Wformat-security"
template <class... A> inline string StringFormat(const char *f, A... a) { char b[1024]; snprintf(b, sizeof b, f, cs(a)...); return b; }
inline string str(const string &s) { return s; }
inline string str(const char *s) { return s; }
template <class T> inline string str(T v) { return std::to_string(v); }
template <class... A> inline void Print(A... a) { string s; ((s += str(a)), ...); S.log.push_back(s); if (S.verbose) printf("%lld %s\n", S.now, s.c_str()); }
template <class... A> inline void Alert(A... a) { Print(a...); }
inline void SendNotification(const string &) {}
inline string IntegerToString(mlong v) { return std::to_string(v); }
inline bool StringToUpper(string &s) { for (auto &c : s) c = (char)toupper(c); return true; }
inline int StringFind(const string &s, const string &x) { size_t p = s.find(x); return p == string::npos ? -1 : (int)p; }
inline double MathAbs(double x) { return std::fabs(x); }
inline double MathMax(double a, double b) { return std::max(a, b); }
inline double MathMin(double a, double b) { return std::min(a, b); }
inline double MathFloor(double x) { return std::floor(x); }
inline double MathRound(double x) { return std::round(x); }
inline double NormalizeDouble(double x, int d) { double k = std::pow(10, d); return std::round(x * k) / k; }
inline datetime TimeCurrent() { return S.now; }
inline void TimeToStruct(datetime t, MqlDateTime &d) { d.hour = (int)(t % 86400 / 3600); d.day_of_week = (int)((t / 86400 + 4) % 7); }
inline bool GlobalVariableCheck(const string &k) { return S.gv.count(k) > 0; }
inline double GlobalVariableGet(const string &k) { return S.gv[k]; }
inline void GlobalVariableSet(const string &k, double v) { S.gv[k] = v; }
inline void GlobalVariableDel(const string &k) { S.gv.erase(k); }
inline mlong MQLInfoInteger(int k) { return k == MQL_TESTER ? S.tester : k == MQL_TRADE_ALLOWED; }
inline mlong TerminalInfoInteger(int) { return 1; }
inline mlong AccountInfoInteger(int k) { return k == ACCOUNT_LOGIN ? 1 : k == ACCOUNT_TRADE_MODE ? S.tradeMode : S.marginMode; }
inline double AccountInfoDouble(int k) { return k == ACCOUNT_EQUITY ? S.equity() : S.equity() - S.margin(); }
inline double SymbolInfoDouble(const string &, int k) {
  switch (k) { case SYMBOL_VOLUME_MIN: return S.lotMin; case SYMBOL_VOLUME_MAX: return S.lotMax; case SYMBOL_VOLUME_STEP: return S.lotStep;
    case SYMBOL_ASK: return S.tick.ask; case SYMBOL_BID: return S.tick.bid; default: return 0.01; }
}
inline bool SymbolInfoTick(const string &, MqlTick &t) { t = S.tick; return true; }
inline int PositionsTotal() { return (int)S.pos.size(); }
inline ulong PositionGetTicket(int i) {
  if (i < 0 || i >= (int)S.pos.size()) return 0;
  if (S.now - S.pos[i].time < S.hideSec) return 0;
  S.sel = i; return (ulong)S.pos[i].ticket;
}
inline string PositionGetString(int) { return S.symbol; }
inline mlong PositionGetInteger(int k) { auto &p = S.pos[S.sel]; return k == POSITION_MAGIC ? p.magic : k == POSITION_TYPE ? p.type : p.ticket; }
inline double PositionGetDouble(int k) {
  auto &p = S.pos[S.sel];
  switch (k) { case POSITION_VOLUME: return p.vol; case POSITION_PRICE_OPEN: return p.open; case POSITION_SWAP: return p.swap;
    case POSITION_PROFIT: return S.pnl(p); case POSITION_SL: return p.sl; default: return p.tp; }
}
inline bool OrderCalcProfit(int type, const string &, double lot, double a, double b, double &r) { r = (type == 0 ? b - a : a - b) * lot * S.contract; return true; }
inline bool OrderCalcMargin(int, const string &, double lot, double p, double &r) { r = p * lot * S.contract / S.leverage; return true; }
inline bool HistoryDealSelect(ulong t) { if (t < 1 || t > S.deals.size()) return false; S.dealSel = &S.deals[t - 1]; return true; }
inline mlong HistoryDealGetInteger(ulong, int k) { return k == DEAL_TYPE ? S.dealSel->type : k == DEAL_MAGIC ? S.dealSel->magic : S.dealSel->reason; }
inline double HistoryDealGetDouble(ulong, int) { return S.dealSel->profit; }
inline string HistoryDealGetString(ulong, int) { return S.dealSel->symbol; }
inline double TesterStatistics(int) { return 0; }
inline void EventSetTimer(int) {}
inline void EventKillTimer() {}
inline void ObjectsDeleteAll(mlong, const string &) {}
inline int ObjectFind(mlong, const string &) { return -1; }
inline bool ObjectCreate(mlong, const string &, int, int, mlong, double) { return true; }
inline bool ObjectSetInteger(mlong, const string &, int, mlong) { return true; }
inline bool ObjectSetString(mlong, const string &, int, const string &) { return true; }
inline void ChartRedraw(mlong) {}

class CTrade {
  mlong magic = 0; uint code = 0;
  bool send(int type, double lot, double sl, double tp, const string &c) {
    S.orders++;
    double px = type == 0 ? S.tick.ask : S.tick.bid, ref = type == 0 ? S.tick.bid : S.tick.ask, sg = type == 0 ? 1 : -1;
    bool bad = S.rejectOrders || lot < S.lotMin - 1e-9 || lot > S.lotMax + 1e-9 || std::fabs(lot / S.lotStep - std::round(lot / S.lotStep)) > 1e-6 ||
               (ref - sl) * sg <= 0 || (tp - ref) * sg <= 0 || S.equity() - S.margin() < px * lot * S.contract / S.leverage;
    if (bad) { S.rejects++; code = TRADE_RETCODE_REJECT; return false; }
    mlong t = S.nextTicket++;
    S.pos.push_back({t, type, lot, px, sl, tp, 0, magic, c, S.now});
    code = TRADE_RETCODE_DONE;
    addDeal({0, type, DEAL_REASON_EXPERT, 0, magic, S.symbol, 0, t});
    return true;
  }
 public:
  void SetExpertMagicNumber(ulong m) { magic = (mlong)m; }
  void SetDeviationInPoints(int) {}
  void SetTypeFillingBySymbol(const string &) {}
  bool Buy(double lot, const string &, double, double sl, double tp, const string &c) { return send(0, lot, sl, tp, c); }
  bool Sell(double lot, const string &, double, double sl, double tp, const string &c) { return send(1, lot, sl, tp, c); }
  bool PositionModify(ulong t, double sl, double tp) {
    for (auto &p : S.pos) if ((ulong)p.ticket == t) {
      double ref = p.type == 0 ? S.tick.bid : S.tick.ask, sg = p.type == 0 ? 1 : -1;
      if (S.rejectModify || (ref - sl) * sg <= 0 || (tp - ref) * sg <= 0) { code = TRADE_RETCODE_REJECT; return false; }
      p.sl = sl; p.tp = tp; code = TRADE_RETCODE_DONE; return true;
    }
    return false;
  }
  bool PositionClose(ulong t) {
    if (S.rejectOrders) { code = TRADE_RETCODE_REJECT; return false; }
    for (size_t i = 0; i < S.pos.size(); i++) if ((ulong)S.pos[i].ticket == t) {
      closePos(i, S.pos[i].type == 0 ? S.tick.bid : S.tick.ask, DEAL_REASON_EXPERT); code = TRADE_RETCODE_DONE; return true;
    }
    return false;
  }
  uint ResultRetcode() { return code; }
  string ResultRetcodeDescription() { return std::to_string(code); }
};

// jedna świeca: najpierw bliższe ekstremum jak w testerze MT5 (świeca wzrostowa: O-L-H-C, spadkowa: O-H-L-C)
template <class F> inline void playBar(const Bar &b, int tf, F onTick) {
  double pt[4] = {b.o, b.c >= b.o ? b.l : b.h, b.c >= b.o ? b.h : b.l, b.c};
  S.now = b.t; rollSwap(); moveTo(b.o, false); onTick();
  double grain = b.o * 0.0003;
  for (int k = 1; k < 4; k++) {
    int n = std::max(1, (int)std::ceil(std::fabs(pt[k] - pt[k - 1]) / grain));
    for (int i = 1; i <= n; i++) {
      S.now = b.t + (mlong)((k - 1 + (double)i / n) / 3 * (tf - 1));
      moveTo(pt[k - 1] + (pt[k] - pt[k - 1]) * i / n, true); onTick();
    }
  }
}
