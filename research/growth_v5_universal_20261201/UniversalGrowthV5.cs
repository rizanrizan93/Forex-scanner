using System;
using System.Collections.Generic;
using System.Linq;
using cAlgo.API;
// Replay-only pilot. V4 source is unchanged when V5 is disabled.
// Cross-symbol seed/growth coexistence; ownership is exclusive within a symbol.
// V5.5 uses normalized realized basket returns, not future outcomes. Exploration
// remains open so a previously weak family can recover; no forced liquidation.
static class UniversalGrowthV5 {
 public static string Mode=>Environment.GetEnvironmentVariable("RESEARCH_V5_MODE")??"off";
 public static bool Enabled=>Mode=="54"||Mode=="55";
 public static bool Rotation=>Mode=="55";
 static readonly Dictionary<(string,string),List<(DateTime At,double Ret)>> settled=new();
 static readonly Dictionary<(string,string,DateTime),double> references=new();
 static readonly Dictionary<(string,string),int> trials=new();
 static readonly List<object> decisions=new();
 public static long SeedOverlapEntries,SeedBudgetBlocks,SeedOwnershipBlocks,SeedMissingQuoteBlocks;
 public static long GrowthBlockedBySeed,RotationBlocks,Explorations,NormalizedSettlements,MissingReferences,EmptyTrackedCleared,MixedFamilyMinutes,ShadowBlocks;
 public static bool ShadowRamp=>Rotation&&Environment.GetEnvironmentVariable("RESEARCH_V5_SHADOW_RAMP")=="1";
 public static double Peak=100;
 public static DateTime? FirstGrowthEntry,FirstSeedEntry;
 public static void Reset(){
   if(Mode!="off"&&Mode!="54"&&Mode!="55")throw new Exception("UNKNOWN_V5_MODE");
   settled.Clear();references.Clear();trials.Clear();decisions.Clear();
   SeedOverlapEntries=SeedBudgetBlocks=SeedOwnershipBlocks=SeedMissingQuoteBlocks=GrowthBlockedBySeed=RotationBlocks=Explorations=NormalizedSettlements=MissingReferences=0;
   EmptyTrackedCleared=MixedFamilyMinutes=ShadowBlocks=0;Peak=100;FirstGrowthEntry=FirstSeedEntry=null;
 }
 public static bool OwnSeed(Position p)=>p.Label?.StartsWith("RZSEED|",StringComparison.Ordinal)==true;
 public static void Observe(double equity){if(Enabled&&double.IsFinite(equity))Peak=Math.Max(Peak,equity);}
 public static void Register(string family,string symbol,DateTime entry,double reference){
   if(!Enabled)return;if(double.IsFinite(reference)&&reference>0)references.TryAdd((family,symbol,entry),reference);
 }
 public static void Record(Trade t){
   if(!Enabled)return;
   string family=t.Origin=="SEED"?"seed":"growth";
   double reference=t.ReferenceBalance;
   if(!(reference>0))reference=references.GetValueOrDefault((family,t.Symbol,t.Entry));
   references.Remove((family,t.Symbol,t.Entry));
   if(t.AcceptedChildren<=0)return;
   if(family=="seed")FirstSeedEntry=FirstSeedEntry??t.Entry;else FirstGrowthEntry=FirstGrowthEntry??t.Entry;
   if(!double.IsFinite(reference)||reference<=0){MissingReferences++;return;}
   var key=(family,t.Symbol);
   if(!settled.TryGetValue(key,out var h))settled[key]=h=new();
   h.Add((t.Exit,Math.Clamp(t.Pnl/reference,-.95,2)));
   NormalizedSettlements++;
 }
 static (int N,double Score) Score(string family,string symbol,DateTime now){
   if(!settled.TryGetValue((family,symbol),out var history))return(0,0);
   var a=history.Where(x=>x.At<now&&x.At>=now.AddDays(-365)).OrderBy(x=>x.At).TakeLast(24).Select(x=>Math.Log(1+x.Ret)).ToArray();
   if(a.Length==0)return(0,0);double mean=a.Average(),sd=Math.Sqrt(a.Select(x=>(x-mean)*(x-mean)).Average());
   return(a.Length,mean*a.Length/(a.Length+8)-.5*sd/Math.Sqrt(a.Length));
 }
 // Opportunities are evaluated only at entry candidates; every fourth
 // opportunity of a disfavored family remains eligible for discovery.
 // BTC has no seed competitor; it remains governed by existing broker/risk filters.
 public static bool Admit(string family,string symbol,DateTime now){
   if(ShadowRamp&&family=="growth"){
     var q=AdaptiveGrowthBrain.V5Evidence(symbol,now);
     // Evidence comes from paired-cost independently settled virtual trades.
     // No growth order merely because the capital threshold has been exceeded.
     bool allowed=q.N>=8&&q.Short>.025&&q.Long>0&&q.Regime!=3&&q.Novelty<4;
     if(!allowed){ShadowBlocks++;decisions.Add(new{At=now,Family=family,Symbol=symbol,Count=q.N,Score=q.Short,OtherCount=0,OtherScore=q.Long,Allowed=false,Exploration=false,Reason="SHADOW_WARMUP_OR_NEGATIVE_EDGE"});return false;}
   }
   if(!Rotation||symbol=="BTCUSD")return true;
   var a=Score(family,symbol,now);var b=Score(family=="seed"?"growth":"seed",symbol,now);
   var key=(family,symbol);bool allow=true,explore=false;
   if(a.N>=8&&b.N>=8&&a.Score+0.0025<b.Score){
     int n=trials.GetValueOrDefault(key)+1;trials[key]=n;allow=n%4==0;explore=allow;
     if(allow)Explorations++;else RotationBlocks++;
   }
   decisions.Add(new{At=now,Family=family,Symbol=symbol,Count=a.N,Score=a.Score,OtherCount=b.N,OtherScore=b.Score,Allowed=allow,Exploration=explore});
   return allow;
 }
 // Smaller starting risk for the growth family only, smoothly scaled by equity.
 public static double SizingFactor(double reference){
   if(!ShadowRamp)return 1;
   return Math.Clamp(.20+.80*Math.Log10(Math.Max(100,reference)/100)/Math.Log10(50),.20,1);
 }
 public static void SelfTest(){
   var d=new DateTime(2020,1,1,0,0,0,DateTimeKind.Utc);
   Reset();var key=("seed","EURUSD");
   settled[key]=new(){(d,.05),(d.AddDays(1),-.2)};
   var a=Score("seed","EURUSD",d.AddHours(1));if(a.N!=1)throw new Exception("V5_LOOKAHEAD");
   var b=Score("seed","EURUSD",d);if(b.N!=0)throw new Exception("V5_SAME_TIME");
   var old=Score("seed","EURUSD",d.AddDays(500));if(old.N!=0)throw new Exception("V5_DECAY");
   Reset();Console.WriteLine("PASS V5 strictly prior settlement, same-time exclusion, expired evidence");
 }
 public static object Audit()=>new{Mode,ShadowRamp,EmptyTrackedCleared,MixedFamilyMinutes,ShadowBlocks,SeedOverlapEntries,SeedBudgetBlocks,SeedOwnershipBlocks,SeedMissingQuoteBlocks,GrowthBlockedBySeed,RotationBlocks,Explorations,NormalizedSettlements,MissingReferences,FirstGrowthEntry,FirstSeedEntry,Peak,Decisions=decisions};
}
