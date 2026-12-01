using System;
using System.Collections.Generic;
using System.Linq;
static class V5Variants{
 public static string Mode=>Environment.GetEnvironmentVariable("RESEARCH_V5_VARIANT")??"off";
 public static bool Regime=>Mode=="53";
 public static bool MultiSeed=>Mode=="MB";
 public static bool ClockOnly=>Mode=="SC";
 public static bool Concurrent=>Regime||MultiSeed;
 public static bool Enabled=>Concurrent||ClockOnly;
 public static long GrowthAllowed,GrowthBlocked,SeedBlocked,SeedBudgetBlocks,SeedConcurrentEntries,SeedMissingQuote,Draining;
 public static int PeakSeedPositions;
 public static readonly List<object> Decisions=new();
 public static void Reset(){if(Mode!="off"&&!Enabled)throw new Exception("INVALID_V5_VARIANT");GrowthAllowed=GrowthBlocked=SeedBlocked=SeedBudgetBlocks=SeedConcurrentEntries=SeedMissingQuote=Draining=0;PeakSeedPositions=0;Decisions.Clear();}
 // Each instrument independently sees only completed UTC daily data.
 // 0 = range or insufficient history, +/-1 = trend, 3 = stress.
 public static bool Growth(string symbol,DateTime at,int side){
   if(!Regime)return true;
   var (r,n,ready)=AdaptiveGrowthBrain.V5Regime(symbol,at);
   bool allow=ready&&n<4&&r==side;
   if(allow)GrowthAllowed++;else GrowthBlocked++;
   Decisions.Add(new{At=at,Symbol=symbol,Side=side,Regime=r,Novelty=n,Ready=ready,Allowed=allow,Family="growth"});
   return allow;
 }
 public static bool Seed(string symbol,DateTime at){
   if(!Regime)return true;
   var(r,n,ready)=AdaptiveGrowthBrain.V5Regime(symbol,at);
   bool allow=!ready||r==0||r==3||n>=4;
   if(!allow)SeedBlocked++;
   Decisions.Add(new{At=at,Symbol=symbol,Side=0,Regime=r,Novelty=n,Ready=ready,Allowed=allow,Family="seed"});
   return allow;
 }
 public static object Audit()=>new{Mode,GrowthAllowed,GrowthBlocked,SeedBlocked,SeedBudgetBlocks,SeedConcurrentEntries,SeedMissingQuote,PeakSeedPositions,Draining,Decisions};
}
