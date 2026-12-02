using System;
namespace Rizan.V5;
// Causal, immutable portfolio envelope. All risk/margin values are account currency;
// units and order step are native broker units. No future or historical selection input.
// This is a flat incremental margin pilot, not broker certification.
public sealed record GrowthSlotConfig(int XauSlots=4,int EurSlots=4,int BtcSlots=2,
 double SymbolStressCap=.025,double PortfolioStressCap=.10,double MarginCap=.50,double Stress=1.5,bool UncappedPositions=false,int? BrokerMaxPositions=null){
 public int? PositionLimit=>UncappedPositions?BrokerMaxPositions:Math.Min(10,BrokerMaxPositions??10);
 public int Slots(string s)=>s=="XAUUSD"?XauSlots:s=="EURUSD"?EurSlots:s=="BTCUSD"?BtcSlots:0;
 public void Validate(){
  if((!UncappedPositions&&(XauSlots<1||EurSlots<1||BtcSlots<1||(long)XauSlots+EurSlots+BtcSlots>10))||(BrokerMaxPositions.HasValue&&BrokerMaxPositions.Value<1)||
     !double.IsFinite(SymbolStressCap)||!double.IsFinite(PortfolioStressCap)||!double.IsFinite(MarginCap)||!double.IsFinite(Stress)||
     SymbolStressCap<=0||SymbolStressCap>PortfolioStressCap||PortfolioStressCap>.10||MarginCap<=0||MarginCap>.50||Stress<1)
   throw new ArgumentException("INVALID_GROWTH_CONFIG");
 }
}
public sealed record GrowthCapacityInput(string Symbol,double DesiredUnits,double MinUnits,double MaxUnits,double Step,
 double RiskPerUnit,double EntryCostPerUnit,double MarginPerUnit,double SymbolOpenRisk,int SymbolPositions);
public static class GrowthEnvelope {
 public static double Scale(double dd)=>dd<.20?1:dd<.30?.75:.35;
 public static double Size(GrowthSlotConfig cfg,AccountSnapshot a,RiskState state,GrowthCapacityInput r){
  cfg.Validate();
  static bool V(double x)=>double.IsFinite(x)&&x>=0;
  if(a==null||r==null||state==null||!a.Reconciled||!a.FeedHealthy||!a.AllProtected||state.Halted||
     !V(state.Peak)||!V(state.Drawdown)||state.Drawdown>=.45||
     !V(a.Equity)||!V(a.Balance)||!V(a.Margin)||!V(a.ReservedMargin)||!V(a.OpenRisk)||!V(a.ReservedRisk)||
     !V(r.DesiredUnits)||!V(r.MinUnits)||!V(r.MaxUnits)||!V(r.Step)||!V(r.RiskPerUnit)||!V(r.EntryCostPerUnit)||
     !V(r.MarginPerUnit)||!V(r.SymbolOpenRisk)||r.SymbolOpenRisk>a.OpenRisk+1e-8||r.MinUnits<=0||r.MaxUnits<r.MinUnits||
     r.Step<=0||r.RiskPerUnit<=0||r.MarginPerUnit<=0||a.Positions<0||a.ReservedPositions<0||r.SymbolPositions<0||
     r.SymbolPositions>a.Positions||cfg.Slots(r.Symbol)==0||
     (cfg.PositionLimit.HasValue&&(long)a.Positions+a.ReservedPositions>=cfg.PositionLimit.Value)||(!cfg.UncappedPositions&&r.SymbolPositions>=cfg.Slots(r.Symbol)))return 0;
  double dd=Math.Max(state.Drawdown,state.Peak>0?Math.Max(0,1-a.Equity/state.Peak):0);
  if(dd>=.45)return 0;
  double scale=Scale(dd);
  // Scale the BUDGET, not the requested size. A normalized approved order
  // remains approved when rechecked at identical snapshot (idempotence).
  double steps=Math.Floor(Math.Min(r.DesiredUnits,r.MaxUnits)/r.Step+1e-10);
  if(!double.IsFinite(steps)||steps<1||steps>1e12)return 0;
  long lo=0,hi=(long)steps;
  bool Fits(long q){
   double u=q*r.Step,c=Math.Min(a.Balance,a.Equity-u*r.EntryCostPerUnit);
   return c>0&&(r.SymbolOpenRisk+u*r.RiskPerUnit)*cfg.Stress<=c*cfg.SymbolStressCap*scale+1e-10&&
    (a.OpenRisk+a.ReservedRisk+u*r.RiskPerUnit)*cfg.Stress<=c*cfg.PortfolioStressCap*scale+1e-10&&
    a.Margin+a.ReservedMargin+u*r.MarginPerUnit<=c*cfg.MarginCap*scale+1e-10;
  }
  while(lo<hi){long q=lo+(hi-lo+1)/2;if(Fits(q))lo=q;else hi=q-1;}
  double volume=lo*r.Step;
  return volume+1e-10>=r.MinUnits&&Fits(lo)?Math.Min(volume,r.DesiredUnits):0;
 }
}

public static class DiagnosticWallet {
 // Strictly separate from continuous historical wallet. Only the preregistered
 // isolated growth diagnostic may use this non-default initial capital.
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_V5_DIAG_INITIAL")!=null;
 public static double Initial=>!Enabled?100:Environment.GetEnvironmentVariable("RESEARCH_V5_DIAG_INITIAL")=="1000000"?1000000:throw new ArgumentException("UNREGISTERED_DIAGNOSTIC_INITIAL");
}
