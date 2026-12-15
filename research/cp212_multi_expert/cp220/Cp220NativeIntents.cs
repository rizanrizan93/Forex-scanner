using System;
using System.Linq;
using System.Collections.Generic;
using cAlgo.API;
using Rizan.Unified;
using X=Rizan.Portfolio.Xau;
// REPLAY ONLY. Native seed and native XAU basket state stay in their original controllers.
// CP220C is an exploratory two-expert admission experiment, not trained independent evidence.
sealed record SeedOffer(DateTime At,string Symbol,int Side,int Module,double Units,double Entry,double Stop,double Target,double PerRisk,double EntryCost,double MarginUnit);
static class Cp220NativeIntents {
 public static string Mode=>Environment.GetEnvironmentVariable("RESEARCH_CP220C_MODE")??"off";
 public static bool Enabled=>Mode!="off";
 public static bool Mixed=>Mode=="mixed";
 static double peak=100;
 static long version,seedOffers,xauOffers,contested,seedAwards,xauAwards,blocked,seedPrepared,xauPrepared,seedActual,xauActual;
 static bool rotate;
 static readonly HashSet<DateTime> earlyXau=new();
 static readonly EvidenceBook empty=new(Array.Empty<Outcome>());
 public static void Reset(AnnualCase p,char way){
  peak=100;version=seedOffers=xauOffers=contested=seedAwards=xauAwards=blocked=seedPrepared=xauPrepared=seedActual=xauActual=0;rotate=false;earlyXau.Clear();
  if(!Enabled)return;
  if(Mode!="audit"&&!Mixed)throw new Exception("CP220C_INVALID_MODE");
  if(way!='B'||p.Mode!="off"||p.Addon!=null||AdaptiveGrowthBrain.Enabled||AdaptiveGrowthBrain.DonorEnabled||AdaptiveGrowthBrain.ReferenceEnabled||AdaptiveGrowthBrain.HybridEnabled||Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")=="1")throw new Exception("CP220C_REQUIRES_PINNED_NATIVE_PATH");
  if(Mixed&&(p.Seed==null||p.EarlyMask!=5||p.XauRisk!=1.65||p.XauTarget!=4.5||p.XauStop!=2.4||p.GrowthRisk!=20.75||p.EarlyRiskMask!=0||Environment.GetEnvironmentVariable("RESEARCH_CAAE_SHADOW")==null))throw new Exception("CP220C_REQUIRES_CP136A_XAU_COMPATIBLE_GEOMETRY");
 }
 public static void Mark(Host h){if(Enabled)peak=Math.Max(peak,h.Account.Equity);}
 public static string Choose(Host h,DateTime at,SeedOffer? s,X.Basket? b){
  if(!Enabled)return "NATIVE";
  Mark(h);
  if(s!=null)seedOffers++;
  if(b!=null)xauOffers++;
  if(s!=null&&b!=null)contested++;
  if(!Mixed)return "NATIVE";
  at=DateTime.SpecifyKind(at,DateTimeKind.Utc);
  var w=new Wallet(++version,at,h.Account.Balance,h.Account.Equity,peak,h.Account.Margin,2*h.GuardOpenRisk(),true);
  if(w.Equity<=0||w.Balance<=0)return "NONE";
  var risk=new Authority();risk.Observe(w,Array.Empty<string>());
  var list=new List<Intent>();
  if(s!=null){
   var sym=h.Symbols.GetSymbol(s.Symbol);
   list.Add(new("S-"+at.Ticks,new Contract("CP136A_SEED","module-"+s.Module,s.Symbol,s.Side,true),at,s.Units,sym.VolumeInUnitsMin,sym.VolumeInUnitsStep,s.MarginUnit,s.EntryCost,2*s.PerRisk,false));
  }
  if(b!=null){
   var sym=h.Symbols.GetSymbol("XAUUSD");var side=b.Side>0?TradeType.Buy:TradeType.Sell;double value=sym.PipValue/sym.PipSize;
   double u=b.InitialWanted;double friction=(sym.Ask-sym.Bid+.10*h.FeeFactor+.06*h.FeeFactor)*value;
   list.Add(new("X-"+at.Ticks,new Contract("CP200_XAU",b.Origin,"XAUUSD",b.Side,true),at,u,sym.VolumeInUnitsMin,sym.VolumeInUnitsStep,sym.GetEstimatedMargin(side,u)/u,friction,2*(Math.Abs(b.Entry-b.Stop)*value+friction),false));
  }
  // Preserve native desired volume rather than silently resize persisted basket geometry.
  var feasible=list.Where(i=>risk.Capacity(i)+1e-8>=i.DesiredUnits).ToArray();
  blocked+=list.Count-feasible.Length;
  if(feasible.Length==0)return "NONE";
  // Research-only neutral exploration at contested timestamps. No trained edge or calendar switch.
  var preferred=feasible.Length==1?feasible[0]:feasible[rotate?1:0];
  if(feasible.Length>1)rotate=!rotate;
  var selected=new Selector(empty,risk).Choose(feasible.Select(i=>i with{Incumbent=i.Id==preferred.Id}),w);
  if(selected==null)return "NONE";
  if(selected.Intent.Contract.Expert=="CP136A_SEED"){seedAwards++;return "SEED";}
  xauAwards++;return "XAU";
 }
 public static void Prepared(string owner,DateTime at,bool yes){if(!Mixed||!yes)return;if(owner=="SEED")seedPrepared++;else if(owner=="XAU"){xauPrepared++;earlyXau.Add(at);}}
 public static void Settled(Trade t){if(!Mixed)return;if(t.Origin=="SEED")seedActual++;else if(t.Symbol=="XAUUSD"&&earlyXau.Remove(t.Entry))xauActual++;}
 public static object Report()=>new{Mode,SeedOffers=seedOffers,XauOffers=xauOffers,Contested=contested,SeedAwards=seedAwards,XauAwards=xauAwards,CapacityBlocked=blocked,SeedPrepared=seedPrepared,XauPrepared=xauPrepared,SeedSettlements=seedActual,XauSettlements=xauActual,Policy="native preview and pre-mutation admission, neutral research exploration only; native host keeps actual send/ACK risk authority"};
}
