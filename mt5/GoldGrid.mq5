//+------------------------------------------------------------------+
//| GoldGrid.mq5 - siatka (grid) na zloto dla MetaTrader 5           |
//|                                                                  |
//| Bez martyngalu: kazdy poziom ma ten sam lot, liczba poziomow     |
//| jest ograniczona, a caly koszyk ma stop loss na serwerze brokera.|
//| Lot jest liczony tak, zeby pelny koszyk zamkniety na stopie      |
//| kosztowal najwyzej InpRiskPercent kapitalu (bez luk cenowych).   |
//+------------------------------------------------------------------+
#property copyright "GoldGrid"
#property version   "1.00"
#property description "Grid na zloto (XAUUSD) ze stopem calego koszyka."
#property description "Domyslnie dziala tylko na koncie DEMO. Wymaga konta typu hedging."

#include <Trade/Trade.mqh>

enum ENUM_GRID_DIR
  {
   GRID_TREND = 0, // Zgodnie z trendem (EMA)
   GRID_BOTH  = 1, // Oba kierunki naraz
   GRID_LONG  = 2, // Tylko kupno
   GRID_SHORT = 3  // Tylko sprzedaż
  };

input group "Bezpieczeństwo"
input bool            InpDemoOnly      = true;       // Działaj tylko na koncie demo
input double          InpRiskPercent   = 1.0;        // Maks. strata jednego koszyka, % kapitału
input double          InpDailyLossPct  = 3.0;        // Dzienny limit straty, % (0 = wyłączony)
input double          InpMaxDrawdownPct= 20.0;       // Spadek od szczytu, który zatrzymuje bota, % (0 = wyłączony)
input group "Siatka"
input ENUM_GRID_DIR   InpDirection     = GRID_TREND; // Kierunek
input int             InpLevels        = 4;          // Liczba poziomów siatki
input double          InpStepAtr       = 3.0;        // Odstęp poziomów = ATR x
input ENUM_TIMEFRAMES InpAtrTf         = PERIOD_H1;  // Interwał ATR
input int             InpAtrPeriod     = 24;         // Okres ATR
input double          InpMinStep       = 2.0;        // Najmniejszy odstęp poziomów, USD
input double          InpTpSteps       = 1.0;        // Cel: średnia cena + tyle odstępów
input double          InpStopSteps     = 1.0;        // Stop: tyle odstępów za ostatnim poziomem
input double          InpFixedLot      = 0.0;        // Stały lot (0 = licz z ryzyka)
input double          InpMaxLot        = 1.0;        // Maks. lot jednego poziomu
input group "Trend (dla kierunku: zgodnie z trendem)"
input ENUM_TIMEFRAMES InpTrendTf       = PERIOD_D1;  // Interwał średniej EMA
input int             InpTrendEma      = 200;        // Okres średniej EMA
input group "Filtry"
input double          InpMaxSpread     = 0.80;       // Maks. spread przy otwieraniu, USD
input int             InpStartHour     = 2;          // Nowe koszyki od godziny (czas serwera)
input int             InpEndHour       = 22;         // Nowe koszyki do godziny (czas serwera)
input bool            InpFridayClose   = true;       // Zamykaj wszystko w piątek
input int             InpFridayHour    = 21;         // Godzina zamknięcia w piątek (czas serwera)
input int             InpCooldownMin   = 240;        // Przerwa po stopie koszyka, minuty
input group "Inne"
input long            InpMagic         = 270001;     // Numer magiczny (inny dla każdego wykresu)
input bool            InpPanel         = true;       // Pokaż panel na wykresie
input bool            InpPush          = false;      // Powiadomienia na telefon

#define PFX "GoldGrid_"
#define DIR_BUY  0
#define DIR_SELL 1

struct Basket
  {
   int               count;
   double            volume;
   double            avg;       // srednia cena wazona lotem
   double            first;     // cena najstarszej pozycji
   double            firstLot;
   double            firstSl;
   double            swap;
   double            profit;    // wynik biezacy razem ze swapem
  };

CTrade   trade;
int      hAtr=INVALID_HANDLE;
int      hEma=INVALID_HANDLE;
int      known[2];              // najwieksza widziana liczba pozycji w koszyku
bool     closing[2];            // koszyk w trakcie zamykania
datetime waitOpen[2];           // po wyslaniu zlecenia czekaj na pojawienie sie pozycji
datetime retryModify[2];
datetime retryClose[2];
datetime lastTry[2];
datetime breach=0;             // od kiedy trwa przekroczenie limitu
string   botStatus="Start";
bool     warnedLot=false;
string   keyPrefix="";         // konto, numer magiczny i symbol

//+------------------------------------------------------------------+
//| Stan zapisany w zmiennych globalnych terminala (przezywa restart) |
//+------------------------------------------------------------------+
string Key(const string name)
  {
   return keyPrefix+name;
  }
double GetVar(const string name,const double def)
  {
   string k=Key(name);
   if(!GlobalVariableCheck(k))
      return def;
   return GlobalVariableGet(k);
  }
void SetVar(const string name,const double v)
  {
   GlobalVariableSet(Key(name),v);
  }
string DirName(const string name,const int dir)
  {
   return name+(dir==DIR_BUY ? "B" : "S");
  }
bool Halted() { return GetVar("halt",0)>0; }
bool Paused() { return GetVar("pause",0)>0; }

void Say(const string msg)
  {
   Print("GoldGrid: ",msg);
   if(InpPush && !MQLInfoInteger(MQL_TESTER))
      SendNotification(StringFormat("GoldGrid %s: %s",_Symbol,msg));
  }

//+------------------------------------------------------------------+
int OnInit()
  {
   bool tester=(bool)MQLInfoInteger(MQL_TESTER);
   string sym=_Symbol;
   StringToUpper(sym);
   if(StringFind(sym,"XAU")<0 && StringFind(sym,"GOLD")<0)
      return Refuse("To bot na złoto. Uruchom go na wykresie XAUUSD albo GOLD.");
   if(InpDemoOnly && !tester && AccountInfoInteger(ACCOUNT_TRADE_MODE)==ACCOUNT_TRADE_MODE_REAL)
      return Refuse("To konto rzeczywiste, a bot jest ustawiony tylko na demo.");
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE)!=ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
      return Refuse("Bot wymaga konta typu hedging. Załóż konto demo z opcją hedging.");
   if(InpLevels<1 || InpLevels>20 || InpStepAtr<=0 || InpTpSteps<=0 || InpStopSteps<=0 ||
      InpRiskPercent<=0 || InpRiskPercent>20 || InpAtrPeriod<1 || InpTrendEma<1 || InpMinStep<=0 ||
      InpMaxLot<=0 || InpFixedLot<0)
     {
      Refuse("Niepoprawne ustawienia (poziomy 1-20, ryzyko 0-20%, odstępy większe od 0).");
      return INIT_PARAMETERS_INCORRECT;
     }

   hAtr=iATR(_Symbol,InpAtrTf,InpAtrPeriod);
   hEma=iMA(_Symbol,InpTrendTf,InpTrendEma,0,MODE_EMA,PRICE_CLOSE);
   if(hAtr==INVALID_HANDLE || hEma==INVALID_HANDLE)
      return Refuse("Nie udało się utworzyć wskaźników ATR lub EMA.");

   trade.SetExpertMagicNumber((ulong)InpMagic);
   trade.SetDeviationInPoints(50);
   trade.SetTypeFillingBySymbol(_Symbol);

   keyPrefix=StringFormat("GG_%s_%s_%s_",IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)),
                          IntegerToString(InpMagic),_Symbol);
   if(tester)
     {
      GlobalVariableDel(Key("halt"));
      GlobalVariableDel(Key("pause"));
      GlobalVariableDel(Key("peak"));
      GlobalVariableDel(Key("day"));
     }
   for(int d=0; d<2; d++)
     {
      known[d]=0;
      closing[d]=false;
      waitOpen[d]=0;
      retryModify[d]=0;
      retryClose[d]=0;
      lastTry[d]=0;
     }
   breach=0;
   EventSetTimer(1);
   PanelCreate();
   return INIT_SUCCEEDED;
  }

int Refuse(const string msg)
  {
   Print("GoldGrid: ",msg);
   if(!MQLInfoInteger(MQL_TESTER))
      Alert("GoldGrid: ",msg);
   return INIT_FAILED;
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   ObjectsDeleteAll(0,PFX);
   if(hAtr!=INVALID_HANDLE)
      IndicatorRelease(hAtr);
   if(hEma!=INVALID_HANDLE)
      IndicatorRelease(hEma);
  }

//+------------------------------------------------------------------+
//| Glowna petla                                                     |
//+------------------------------------------------------------------+
void OnTick()
  {
   MqlTick t;
   if(!SymbolInfoTick(_Symbol,t) || t.bid<=0 || t.ask<=0)
      return;
   bool blocked=CheckLimits();
   if(blocked || FridayStop())
     {
      closing[DIR_BUY]=true;
      closing[DIR_SELL]=true;
     }
   for(int d=0; d<2; d++)
      ManageBasket(d,t);
   if(!blocked)
      for(int d=0; d<2; d++)
         TryStart(d,t);
  }

void OnTimer()
  {
   PanelUpdate();
  }

//--- limity konta; true = handel zablokowany, pozycje maja byc zamkniete
bool CheckLimits()
  {
   double eq=AccountInfoDouble(ACCOUNT_EQUITY);
   if(eq<=0)
      return true;
   double peak=GetVar("peak",eq);
   if(eq>=peak)
     {
      peak=eq;
      SetVar("peak",peak);
     }
   double today=(double)(long)(TimeCurrent()/86400);
   if(GetVar("day",-1)!=today)
     {
      SetVar("day",today);
      SetVar("dayEq",eq);
      SetVar("dayStop",0);
     }
   if(Halted())
     {
      botStatus="ZATRZYMANY: limit spadku kapitału";
      return true;
     }
   double dayEq=GetVar("dayEq",eq);
   bool overDd =InpMaxDrawdownPct>0 && (peak-eq)/peak*100.0>=InpMaxDrawdownPct;
   bool overDay=InpDailyLossPct>0 && dayEq>0 && GetVar("dayStop",0)<=0 && (dayEq-eq)/dayEq*100.0>=InpDailyLossPct;
   //--- wyplata z konta wyglada przez chwile jak strata, wiec przekroczenie musi potrwac
   if(!overDd && !overDay)
      breach=0;
   else
     {
      if(breach==0)
         breach=TimeCurrent();
      if(TimeCurrent()-breach<3)
        {
         overDd=false;
         overDay=false;
        }
     }
   if(overDd)
     {
      SetVar("halt",1);
      botStatus="ZATRZYMANY: limit spadku kapitału";
      Say(StringFormat("Kapitał spadł o %.1f%% od szczytu. Zamykam pozycje i zatrzymuję bota.",(peak-eq)/peak*100.0));
      return true;
     }
   if(overDay)
     {
      SetVar("dayStop",1);
      Say(StringFormat("Dzienna strata %.1f%%. Zamykam pozycje, wracam jutro.",(dayEq-eq)/dayEq*100.0));
     }
   if(GetVar("dayStop",0)>0)
     {
      botStatus="Dzienny limit straty, wraca jutro";
      return true;
     }
   return false;
  }

bool FridayStop()
  {
   if(!InpFridayClose)
      return false;
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(),dt);
   return (dt.day_of_week==5 && dt.hour>=InpFridayHour) || dt.day_of_week==6;
  }

//+------------------------------------------------------------------+
//| Koszyk pozycji                                                   |
//+------------------------------------------------------------------+
bool SelectOwn(const int i,const int dir)
  {
   ulong ticket=PositionGetTicket(i);
   if(ticket==0)
      return false;
   if(PositionGetString(POSITION_SYMBOL)!=_Symbol || PositionGetInteger(POSITION_MAGIC)!=InpMagic)
      return false;
   long type=PositionGetInteger(POSITION_TYPE);
   return (dir==DIR_BUY) ? type==POSITION_TYPE_BUY : type==POSITION_TYPE_SELL;
  }

void ReadBasket(const int dir,Basket &b)
  {
   b.count=0;
   b.volume=0;
   b.avg=0;
   b.first=0;
   b.firstLot=0;
   b.firstSl=0;
   b.swap=0;
   b.profit=0;
   long firstTicket=0;
   for(int i=PositionsTotal()-1; i>=0; i--)
     {
      if(!SelectOwn(i,dir))
         continue;
      long   ticket=PositionGetInteger(POSITION_TICKET);
      double vol=PositionGetDouble(POSITION_VOLUME);
      double open=PositionGetDouble(POSITION_PRICE_OPEN);
      double swap=PositionGetDouble(POSITION_SWAP);
      b.count++;
      b.volume+=vol;
      b.avg+=vol*open;
      b.swap+=swap;
      b.profit+=PositionGetDouble(POSITION_PROFIT)+swap;
      if(firstTicket==0 || ticket<firstTicket)
        {
         firstTicket=ticket;
         b.first=open;
         b.firstLot=vol;
         b.firstSl=PositionGetDouble(POSITION_SL);
        }
     }
   if(b.volume>0)
      b.avg/=b.volume;
  }

double StopDistance(const double step) { return (InpLevels-1+InpStopSteps)*step; }

//--- odstep ustalony przy starcie koszyka; w razie braku zapisu odtwarzany ze stopa
double BasketStep(const int dir,const Basket &b)
  {
   double step=GetVar(DirName("step",dir),0);
   if(step>0)
      return step;
   if(b.firstSl>0)
      step=MathAbs(b.first-b.firstSl)/(InpLevels-1+InpStopSteps);
   if(step<InpMinStep)
      step=MathMax(CurrentStep(),InpMinStep);
   SetVar(DirName("step",dir),step);
   return step;
  }

void CloseBasket(const int dir)
  {
   if(TimeCurrent()<retryClose[dir])
      return;
   for(int i=PositionsTotal()-1; i>=0; i--)
      if(SelectOwn(i,dir))
        {
         ulong ticket=(ulong)PositionGetInteger(POSITION_TICKET);
         if(!trade.PositionClose(ticket))
           {
            retryClose[dir]=TimeCurrent()+2;
            Print("GoldGrid: zamknięcie nieudane, ponowię: ",trade.ResultRetcodeDescription());
           }
        }
  }

void ManageBasket(const int dir,const MqlTick &t)
  {
   Basket b;
   ReadBasket(dir,b);
   if(b.count==0)
     {
      if(TimeCurrent()>=waitOpen[dir])
         known[dir]=0;
      closing[dir]=false;
      return;
     }
   //--- czesc koszyka zamknal serwer (TP/SL) albo uzytkownik: zamknij reszte
   if(b.count<known[dir])
      closing[dir]=true;
   if(b.count>known[dir])
     {
      known[dir]=b.count;
      waitOpen[dir]=0;
     }

   double step=BasketStep(dir,b);
   double sign=(dir==DIR_BUY) ? 1.0 : -1.0;
   double pxClose=(dir==DIR_BUY) ? t.bid : t.ask;   // cena zamkniecia
   double pxOpen=(dir==DIR_BUY) ? t.ask : t.bid;   // cena otwarcia
   double unit=MoneyPerUnit(dir,pxOpen);
   double carry=(unit>0 && b.swap<0) ? -b.swap/(unit*b.volume) : 0.0;
   double sl=NormPrice(b.first-sign*StopDistance(step));
   double tp=NormPrice(b.avg+sign*(InpTpSteps*step+carry));

   if((pxClose-sl)*sign<=0 || (pxClose-tp)*sign>=0)
      closing[dir]=true;
   if(closing[dir])
     {
      CloseBasket(dir);
      return;
     }
   SyncStops(dir,sl,tp,step);

   if(b.count<InpLevels && TimeCurrent()>=waitOpen[dir] && (pxOpen-(b.first-sign*b.count*step))*sign<=0)
     {
      if(t.ask-t.bid>InpMaxSpread || (pxOpen-sl)*sign<step*0.25)
         return;
      double navg=(b.avg*b.volume+pxOpen*b.firstLot)/(b.volume+b.firstLot);
      OpenLevel(dir,b.firstLot,sl,NormPrice(navg+sign*(InpTpSteps*step+carry)),b.count+1);
     }
  }

//--- wspolny SL i TP na kazdej pozycji, trzymane na serwerze brokera
void SyncStops(const int dir,const double sl,const double tp,const double step)
  {
   if(TimeCurrent()<retryModify[dir])
      return;
   double tol=MathMax(SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE)*1.5,step*0.01);
   for(int i=PositionsTotal()-1; i>=0; i--)
     {
      if(!SelectOwn(i,dir))
         continue;
      if(MathAbs(PositionGetDouble(POSITION_SL)-sl)<tol && MathAbs(PositionGetDouble(POSITION_TP)-tp)<tol)
         continue;
      if(!trade.PositionModify((ulong)PositionGetInteger(POSITION_TICKET),sl,tp))
        {
         retryModify[dir]=TimeCurrent()+5;
         Print("GoldGrid: zmiana SL/TP nieudana, ponowię: ",trade.ResultRetcodeDescription());
        }
     }
  }

//+------------------------------------------------------------------+
//| Nowy koszyk                                                      |
//+------------------------------------------------------------------+
void TryStart(const int dir,const MqlTick &t)
  {
   if(known[dir]>0)
     {
      botStatus="Prowadzi siatkę";
      return;
     }
   if(TimeCurrent()<waitOpen[dir] || TimeCurrent()<lastTry[dir]+60)
      return;
   lastTry[dir]=TimeCurrent();
   if(known[DIR_BUY]+known[DIR_SELL]==0)
      botStatus="Czeka na warunki wejścia";
   if(Paused())
     {
      botStatus="PAUZA";
      return;
     }
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(),dt);
   if(FridayStop() || dt.day_of_week==0 || !HourAllowed(dt.hour))
     {
      botStatus="Poza godzinami handlu";
      return;
     }
   if((double)TimeCurrent()<GetVar(DirName("stop",dir),0)+InpCooldownMin*60.0)
     {
      botStatus="Przerwa po stopie";
      return;
     }
   if(t.ask-t.bid>InpMaxSpread)
     {
      botStatus="Za duży spread";
      return;
     }
   if(!DirectionAllowed(dir))
      return;
   double step=CurrentStep();
   if(step<=0)
      return;
   double price=(dir==DIR_BUY) ? t.ask : t.bid;
   double lot=CalcLot(dir,price,step,t.ask-t.bid);
   if(lot<=0)
     {
      botStatus="Za mały kapitał na to ryzyko";
      return;
     }
   double sign=(dir==DIR_BUY) ? 1.0 : -1.0;
   SetVar(DirName("step",dir),step);
   if(OpenLevel(dir,lot,NormPrice(price-sign*StopDistance(step)),NormPrice(price+sign*InpTpSteps*step),1))
      known[dir]=1;
  }

bool HourAllowed(const int hour)
  {
   if(InpStartHour==InpEndHour)
      return true;
   if(InpStartHour<InpEndHour)
      return hour>=InpStartHour && hour<InpEndHour;
   return hour>=InpStartHour || hour<InpEndHour;
  }

bool DirectionAllowed(const int dir)
  {
   if(InpDirection==GRID_BOTH)
      return true;
   if(InpDirection==GRID_LONG)
      return dir==DIR_BUY;
   if(InpDirection==GRID_SHORT)
      return dir==DIR_SELL;
   double ema[1],cls[1];
   if(BarsCalculated(hEma)<InpTrendEma || CopyBuffer(hEma,0,1,1,ema)!=1 || CopyClose(_Symbol,InpTrendTf,1,1,cls)!=1)
     {
      botStatus="Czeka na historię cen (EMA)";
      return false;
     }
   return (dir==DIR_BUY) ? cls[0]>ema[0] : cls[0]<ema[0];
  }

double CurrentStep()
  {
   double atr[1];
   if(BarsCalculated(hAtr)<=InpAtrPeriod || CopyBuffer(hAtr,0,1,1,atr)!=1 || atr[0]<=0)
     {
      botStatus="Czeka na historię cen (ATR)";
      return 0;
     }
   return MathMax(atr[0]*InpStepAtr,InpMinStep);
  }

//--- ile waluty konta daje ruch ceny o 1 USD przy 1 locie
double MoneyPerUnit(const int dir,const double price)
  {
   double profit=0;
   ENUM_ORDER_TYPE type=(dir==DIR_BUY) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   if(!OrderCalcProfit(type,_Symbol,1.0,price,price+1.0,profit))
      return 0;
   return MathAbs(profit);
  }

double CalcLot(const int dir,const double price,const double step,const double spread)
  {
   double vmin=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
   double vmax=MathMin(SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX),InpMaxLot);
   double vstep=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP);
   double unit=MoneyPerUnit(dir,price);
   if(unit<=0 || vstep<=0)
      return 0;
   //--- suma odleglosci wszystkich poziomow od stopa
   double dist=0;
   for(int i=0; i<InpLevels; i++)
      dist+=(i+InpStopSteps)*step+spread;
   double budget=AccountInfoDouble(ACCOUNT_EQUITY)*InpRiskPercent/100.0;
   double lot=(InpFixedLot>0) ? InpFixedLot : budget/(dist*unit);
   //--- depozyt pelnego koszyka najwyzej 50% wolnych srodkow
   double margin=0;
   ENUM_ORDER_TYPE type=(dir==DIR_BUY) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   if(!OrderCalcMargin(type,_Symbol,1.0,price,margin))
      return 0;
   if(margin>0)
      lot=MathMin(lot,AccountInfoDouble(ACCOUNT_MARGIN_FREE)*0.5/(margin*InpLevels));
   lot=MathFloor(MathMin(lot,vmax)/vstep+1e-9)*vstep;
   if(lot<vmin-1e-9)
     {
      if(!warnedLot)
         Say(StringFormat("Najmniejszy lot %.2f przekracza ryzyko %.1f%%: strata pełnego koszyka %.2f przy limicie %.2f. Potrzebny większy kapitał albo rachunek centowy.",
                          vmin,InpRiskPercent,dist*unit*vmin,budget));
      warnedLot=true;
      return 0;
     }
   warnedLot=false;
   return NormalizeDouble(lot,8);
  }

bool OpenLevel(const int dir,const double lot,const double sl,const double tp,const int level)
  {
   string comment=StringFormat("GoldGrid %d/%d",level,InpLevels);
   waitOpen[dir]=TimeCurrent()+10;
   bool sent=(dir==DIR_BUY) ? trade.Buy(lot,_Symbol,0.0,sl,tp,comment) : trade.Sell(lot,_Symbol,0.0,sl,tp,comment);
   uint code=trade.ResultRetcode();
   if(!sent || (code!=TRADE_RETCODE_DONE && code!=TRADE_RETCODE_DONE_PARTIAL && code!=TRADE_RETCODE_PLACED))
     {
      botStatus="Broker odrzucił zlecenie";
      Print("GoldGrid: zlecenie odrzucone: ",trade.ResultRetcodeDescription());
      return false;
     }
   return true;
  }

double NormPrice(const double price)
  {
   double tick=SymbolInfoDouble(_Symbol,SYMBOL_TRADE_TICK_SIZE);
   if(tick<=0)
      return NormalizeDouble(price,_Digits);
   return NormalizeDouble(MathRound(price/tick)*tick,_Digits);
  }

//+------------------------------------------------------------------+
//| Zdarzenia konta: stop koszyka, wplaty i wyplaty                  |
//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans,const MqlTradeRequest &request,const MqlTradeResult &result)
  {
   if(trans.type!=TRADE_TRANSACTION_DEAL_ADD || trans.deal==0 || !HistoryDealSelect(trans.deal))
      return;
   if(HistoryDealGetInteger(trans.deal,DEAL_TYPE)==DEAL_TYPE_BALANCE)
     {
      //--- wplata lub wyplata nie jest zyskiem ani strata
      double amount=HistoryDealGetDouble(trans.deal,DEAL_PROFIT);
      double eq=AccountInfoDouble(ACCOUNT_EQUITY);
      SetVar("peak",MathMax(GetVar("peak",eq-amount)+amount,eq));
      SetVar("dayEq",GetVar("dayEq",eq-amount)+amount);
      return;
     }
   if(HistoryDealGetString(trans.deal,DEAL_SYMBOL)!=_Symbol || HistoryDealGetInteger(trans.deal,DEAL_MAGIC)!=InpMagic)
      return;
   if(HistoryDealGetInteger(trans.deal,DEAL_REASON)==DEAL_REASON_SL)
     {
      int dir=(HistoryDealGetInteger(trans.deal,DEAL_TYPE)==DEAL_TYPE_SELL) ? DIR_BUY : DIR_SELL;
      SetVar(DirName("stop",dir),(double)TimeCurrent());
     }
  }

//+------------------------------------------------------------------+
//| Panel                                                            |
//+------------------------------------------------------------------+
bool PanelOn()
  {
   return InpPanel && (!MQLInfoInteger(MQL_TESTER) || MQLInfoInteger(MQL_VISUAL_MODE));
  }

void Label(const string name,const int x,const int y,const string text,const color clr,const int size)
  {
   string id=StringFormat("%s%s",PFX,name);
   if(ObjectFind(0,id)<0)
     {
      ObjectCreate(0,id,OBJ_LABEL,0,0,0);
      ObjectSetInteger(0,id,OBJPROP_CORNER,CORNER_LEFT_UPPER);
      ObjectSetInteger(0,id,OBJPROP_XDISTANCE,x);
      ObjectSetInteger(0,id,OBJPROP_YDISTANCE,y);
      ObjectSetInteger(0,id,OBJPROP_FONTSIZE,size);
      ObjectSetInteger(0,id,OBJPROP_SELECTABLE,false);
      ObjectSetString(0,id,OBJPROP_FONT,"Segoe UI");
     }
   ObjectSetInteger(0,id,OBJPROP_COLOR,clr);
   ObjectSetString(0,id,OBJPROP_TEXT,text);
  }

void Button(const string name,const int x,const int y,const int w,const string text,const color bg)
  {
   string id=StringFormat("%s%s",PFX,name);
   if(ObjectFind(0,id)<0)
     {
      ObjectCreate(0,id,OBJ_BUTTON,0,0,0);
      ObjectSetInteger(0,id,OBJPROP_CORNER,CORNER_LEFT_UPPER);
      ObjectSetInteger(0,id,OBJPROP_XDISTANCE,x);
      ObjectSetInteger(0,id,OBJPROP_YDISTANCE,y);
      ObjectSetInteger(0,id,OBJPROP_XSIZE,w);
      ObjectSetInteger(0,id,OBJPROP_YSIZE,26);
      ObjectSetInteger(0,id,OBJPROP_FONTSIZE,9);
      ObjectSetInteger(0,id,OBJPROP_COLOR,clrWhite);
     }
   ObjectSetInteger(0,id,OBJPROP_BGCOLOR,bg);
   ObjectSetString(0,id,OBJPROP_TEXT,text);
  }

void PanelCreate()
  {
   if(!PanelOn())
      return;
   string id=StringFormat("%s%s",PFX,"bg");
   ObjectCreate(0,id,OBJ_RECTANGLE_LABEL,0,0,0);
   ObjectSetInteger(0,id,OBJPROP_CORNER,CORNER_LEFT_UPPER);
   ObjectSetInteger(0,id,OBJPROP_XDISTANCE,10);
   ObjectSetInteger(0,id,OBJPROP_YDISTANCE,24);
   ObjectSetInteger(0,id,OBJPROP_XSIZE,310);
   ObjectSetInteger(0,id,OBJPROP_YSIZE,204);
   ObjectSetInteger(0,id,OBJPROP_BGCOLOR,C'24,28,36');
   ObjectSetInteger(0,id,OBJPROP_BORDER_TYPE,BORDER_FLAT);
   ObjectSetInteger(0,id,OBJPROP_COLOR,C'70,78,92');
   PanelUpdate();
  }

string BasketText(const string name,const Basket &b)
  {
   if(b.count==0)
      return StringFormat("%s: brak pozycji",name);
   return StringFormat("%s: %d/%d poz., %.2f lot, wynik %+.2f",name,b.count,InpLevels,b.volume,b.profit);
  }

void PanelUpdate()
  {
   if(!PanelOn())
      return;
   Basket buy,sell;
   ReadBasket(DIR_BUY,buy);
   ReadBasket(DIR_SELL,sell);
   double eq=AccountInfoDouble(ACCOUNT_EQUITY);
   double peak=GetVar("peak",eq);
   double dayEq=GetVar("dayEq",eq);
   double dd=(peak>0) ? (peak-eq)/peak*100.0 : 0;
   double day=(dayEq>0) ? (eq-dayEq)/dayEq*100.0 : 0;
   bool   real=(AccountInfoInteger(ACCOUNT_TRADE_MODE)==ACCOUNT_TRADE_MODE_REAL);
   bool   algo=TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) && MQLInfoInteger(MQL_TRADE_ALLOWED);
   string st=botStatus;
   if(Paused())
      st="PAUZA: bez nowych koszyków";
   if(Halted())
      st="ZATRZYMANY: limit spadku kapitału";
   if(!algo)
      st="Włącz przycisk Algo Trading";
   color warn=(Halted() || Paused() || !algo) ? clrOrange : clrSilver;
   Label("title",22,32,StringFormat("GoldGrid 1.00   konto %s",real ? "RZECZYWISTE" : "DEMO"),real ? clrOrange : clrGold,11);
   Label("status",22,58,st,warn,9);
   Label("buy",22,80,BasketText("Kupno",buy),clrWhite,9);
   Label("sell",22,100,BasketText("Sprzedaż",sell),clrWhite,9);
   Label("day",22,124,StringFormat("Dziś: %+.2f%%  (limit -%.1f%%)",day,InpDailyLossPct),clrSilver,9);
   Label("dd",22,144,StringFormat("Spadek od szczytu: %.2f%%  (limit %.1f%%)",dd,InpMaxDrawdownPct),clrSilver,9);
   Label("spread",22,164,StringFormat("Spread: %.2f USD",SymbolInfoDouble(_Symbol,SYMBOL_ASK)-SymbolInfoDouble(_Symbol,SYMBOL_BID)),clrSilver,9);
   Button("pause",22,192,130,(Paused() || Halted()) ? "WZNÓW" : "PAUZA",C'52,92,150');
   Button("close",166,192,140,"ZAMKNIJ WSZYSTKO",C'160,52,52');
   ChartRedraw(0);
  }

void OnChartEvent(const int id,const long &lparam,const double &dparam,const string &sparam)
  {
   if(id!=CHARTEVENT_OBJECT_CLICK)
      return;
   if(sparam==StringFormat("%s%s",PFX,"pause"))
     {
      if(Halted())
        {
         //--- swiadome wznowienie po limicie spadku: szczyt liczony od nowa
         SetVar("halt",0);
         SetVar("pause",0);
         SetVar("peak",AccountInfoDouble(ACCOUNT_EQUITY));
        }
      else
         SetVar("pause",Paused() ? 0 : 1);
     }
   else
      if(sparam==StringFormat("%s%s",PFX,"close"))
        {
         SetVar("pause",1);
         closing[DIR_BUY]=true;
         closing[DIR_SELL]=true;
         CloseBasket(DIR_BUY);
         CloseBasket(DIR_SELL);
         Say("Zamknięto wszystko, bot w pauzie.");
        }
      else
         return;
   ObjectSetInteger(0,sparam,OBJPROP_STATE,false);
   PanelUpdate();
  }

//--- kryterium optymalizacji w testerze (Custom max): zysk do obsuniecia
double OnTester()
  {
   double dd=TesterStatistics(STAT_EQUITY_DD);
   if(dd<=0 || TesterStatistics(STAT_TRADES)<50)
      return 0;
   return TesterStatistics(STAT_PROFIT)/dd;
  }
//+------------------------------------------------------------------+
