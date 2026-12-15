using System;
using cAlgo.API;
using Rizan.Portfolio;
using Rizan.Unified;
// Read-only audit of the existing native CP200 order path. Never changes orders.
static class Cp220NativeAudit {
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220_AUDIT")=="1";
 static Authority risk=new();
 static double peak=100;
 static long version,seen,full,reduced,blocked,invalid;
 public static void Reset(){risk=new();peak=100;version=seen=full=reduced=blocked=invalid=0;}
 public static void Observe(RizanPortfolio h){if(Enabled)peak=Math.Max(peak,h.Account.Equity);}
 public static void BeforeSend(RizanPortfolio h,TradeType side,string symbol,double units,string label,double sl){
  if(!Enabled)return;
  seen++;
  try{
   Observe(h);
   if(symbol!="XAUUSD"||SeedSettings.Current!=null||units<=0||sl<=0){invalid++;return;}
   var s=h.Symbols.GetSymbol(symbol);double value=s.PipValue/s.PipSize;
   double margin=s.GetEstimatedMargin(side,units)/units;
   // Diagnostic friction bound, not a calibrated tail-loss distribution.
   double friction=(s.Ask-s.Bid+.10*h.FeeFactor+.06*h.FeeFactor)*value;
   double loss=2*(sl*s.PipSize*value+friction);
   var at=DateTime.SpecifyKind(h.Server.TimeInUtc,DateTimeKind.Utc);
   risk.Observe(new Wallet(++version,at,h.Account.Balance,h.Account.Equity,peak,h.Account.Margin,2*h.GuardOpenRisk(),true),Array.Empty<string>());
   var id="native-"+version;
   var i=new Intent(id,new Contract("CP200","recovered-B-F040",symbol,side==TradeType.Buy?1:-1,true),at,units,s.VolumeInUnitsMin,s.VolumeInUnitsStep,margin,friction,loss,true);
   double available=risk.Capacity(i);
   if(available<=0)blocked++;else if(available+1e-8<units)reduced++;else full++;
  }catch(Exception){invalid++;risk.Fault();}
 }
 public static object Report()=>new{Enabled,OrdersSeen=seen,Full=full,Reduced=reduced,Blocked=blocked,Invalid=invalid,Faulted=risk.Faulted,Policy="AUDIT_ONLY; hypothetical capacity; does not authorize or alter native orders; conservative 2x stop-risk bound"};
}
