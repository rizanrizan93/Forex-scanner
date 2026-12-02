using System;
using System.Collections.Generic;
using System.Linq;
namespace Rizan.V5;

// Explicit research margin assumptions. The symbol/account metadata MUST be
// refreshed from the broker before real execution. Units are not lots.
public sealed record LeverageTier(decimal? UpperGrossNotional,decimal Leverage);
public sealed record SymbolCapacity(decimal MinUnits,decimal MaxUnitsPerOrder,decimal StepUnits,
 decimal AccountCurrencyNotionalPerUnit,decimal ExistingGrossNotional,decimal ExistingSymbolMargin,
 IReadOnlyList<LeverageTier> Tiers);
public sealed record CapacityRequest(decimal DesiredUnits,decimal RiskPerUnit,decimal RiskBudget,
 decimal MarginBudget,int FreePositionSlots);
public sealed record CapacityPlan(decimal TotalUnits,decimal Risk,decimal IncrementalMargin,
 IReadOnlyList<decimal> OrderUnits,string Reason){
 public bool Allowed=>TotalUnits>0;
}
public static class BrokerCapacityPlanner {
 const long MaxSteps=1_000_000_000_000L;
 static CapacityPlan Deny(string reason)=>new(0,0,0,Array.Empty<decimal>(),reason);
 static bool Valid(SymbolCapacity s,CapacityRequest r){
  if(s.MinUnits<=0||s.MaxUnitsPerOrder<s.MinUnits||s.StepUnits<=0||s.AccountCurrencyNotionalPerUnit<=0||
     s.ExistingGrossNotional<0||s.ExistingSymbolMargin<0||
     r.DesiredUnits<=0||r.RiskPerUnit<=0||r.RiskBudget<=0||r.MarginBudget<=0||
     r.FreePositionSlots<1||r.FreePositionSlots>100||s.Tiers==null||s.Tiers.Count==0)return false;
  decimal prior=0,lev=decimal.MaxValue;
  for(int i=0;i<s.Tiers.Count;i++){
   var t=s.Tiers[i];if(t==null||t.Leverage<1||t.Leverage>lev)return false;
   if(t.UpperGrossNotional is decimal upper){if(upper<=prior||i==s.Tiers.Count-1)return false;prior=upper;}
   else if(i!=s.Tiers.Count-1)return false;
   lev=t.Leverage;
  }return true;
 }
 static decimal Marginal(SymbolCapacity s,decimal exposure){
  decimal lower=0,total=0;
  foreach(var tier in s.Tiers){
   decimal upper=tier.UpperGrossNotional??exposure;
   decimal width=Math.Max(0,Math.Min(exposure,upper)-lower);
   total+=width/tier.Leverage;
   if(exposure<=upper)return total;
   lower=upper;
  }throw new ArgumentException("TIER_COVERAGE");
 }
 static decimal LastTierLeverage(SymbolCapacity s,decimal exposure){
  foreach(var t in s.Tiers)if(!t.UpperGrossNotional.HasValue||exposure<=t.UpperGrossNotional.Value)return t.Leverage;
  throw new ArgumentException("TIER_COVERAGE");
 }
 public static decimal EstimateIncrementalMargin(SymbolCapacity s,decimal units){
  if(units<0)throw new ArgumentException("UNITS");
  if(units==0)return 0;
  decimal total=s.ExistingGrossNotional+units*s.AccountCurrencyNotionalPerUnit;
  decimal marginal=Marginal(s,total)-Marginal(s,s.ExistingGrossNotional);
  decimal repriced=Math.Max(0,total/LastTierLeverage(s,total)-s.ExistingSymbolMargin);
  return Math.Max(marginal,repriced);
 }
 public static CapacityPlan Plan(SymbolCapacity s,CapacityRequest r){
  try{
   if(!Valid(s,r))return Deny("INVALID_OR_UNKNOWN_METADATA");
   decimal mn=decimal.Ceiling(s.MinUnits/s.StepUnits),mx=decimal.Floor(s.MaxUnitsPerOrder/s.StepUnits);
   decimal desired=decimal.Floor(r.DesiredUnits/s.StepUnits);
   if(mx<mn||desired<mn)return Deny("BELOW_BROKER_MINIMUM");
   if(mx>MaxSteps||mn>MaxSteps||desired>MaxSteps)return Deny("UNSUPPORTED_STEP_RANGE");
   long min=(long)mn,max=(long)mx,wanted=(long)desired,best=0;int bestCount=0;
   bool Fits(long steps){
    decimal units=steps*s.StepUnits;
    return units*r.RiskPerUnit<=r.RiskBudget&&EstimateIncrementalMargin(s,units)<=r.MarginBudget;
   }
   // Search EACH feasible child count: min-order constraints can make the
   // feasible volume domain discontinuous across child counts.
   for(int n=1;n<=r.FreePositionSlots;n++){
    long lo=min*n,hi=Math.Min(max*n,wanted);
    if(lo>hi||!Fits(lo))continue;
    long left=lo,right=hi;
    while(left<right){long mid=left+(right-left+1)/2;if(Fits(mid))left=mid;else right=mid-1;}
    if(left>best){best=left;bestCount=n;}
   }
   if(best==0)return Deny("INSUFFICIENT_RISK_MARGIN_OR_SLOTS");
   var children=new List<decimal>(bestCount);long remaining=best;
   for(int i=0;i<bestCount;i++){
    long steps=Math.Min(max,remaining-min*(bestCount-i-1));
    if(steps<min||steps>max)return Deny("SPLIT_INVARIANT");
    children.Add(steps*s.StepUnits);remaining-=steps;
   }
   decimal total=best*s.StepUnits,risk=total*r.RiskPerUnit,margin=EstimateIncrementalMargin(s,total);
   if(remaining!=0||children.Sum()!=total||total>r.DesiredUnits||risk>r.RiskBudget||margin>r.MarginBudget)return Deny("POST_ROUNDING_INVARIANT");
   return new(total,risk,margin,children.ToArray(),total<r.DesiredUnits?"REDUCED":"ALLOW");
  }catch(OverflowException){return Deny("ARITHMETIC_OVERFLOW");}
 }
}
// Group only exact compatible contracts. Partial exits of distinct contracts
// require separate virtual sub-ledgers, not silent consolidation.
public sealed record OrderIntent(string SignalId,string Symbol,string Side,string EntryType,
 DateTimeOffset DecisionAt,decimal EntryPrice,decimal StopPrice,decimal TargetPrice,
 string ExitPolicyHash,string LifecyclePolicyHash,decimal Units);
public sealed record ConsolidatedIntent(OrderIntent Contract,IReadOnlyList<string> SourceIds,decimal Units);
public static class BasketConsolidation {
 public static IReadOnlyList<ConsolidatedIntent> Group(IEnumerable<OrderIntent> source){
  var rows=source.ToArray();
  if(rows.Any(x=>x.Units<=0||x.EntryPrice<=0||x.StopPrice<=0||x.TargetPrice<=0||
   string.IsNullOrWhiteSpace(x.SignalId)||string.IsNullOrWhiteSpace(x.Symbol)||
   string.IsNullOrWhiteSpace(x.EntryType)||string.IsNullOrWhiteSpace(x.ExitPolicyHash)||string.IsNullOrWhiteSpace(x.LifecyclePolicyHash)||
   (x.Side!="BUY"&&x.Side!="SELL")||
   (x.Side=="BUY"&&!(x.StopPrice<x.EntryPrice&&x.EntryPrice<x.TargetPrice))||
   (x.Side=="SELL"&&!(x.TargetPrice<x.EntryPrice&&x.EntryPrice<x.StopPrice)))||
   rows.Select(x=>x.SignalId).Distinct(StringComparer.Ordinal).Count()!=rows.Length)
   throw new ArgumentException("INVALID_OR_DUPLICATE_INTENT");
  return rows.GroupBy(x=>new{x.Symbol,x.Side,x.EntryType,x.DecisionAt,x.EntryPrice,x.StopPrice,x.TargetPrice,x.ExitPolicyHash,x.LifecyclePolicyHash})
   .Select(g=>new ConsolidatedIntent(g.First(),g.Select(x=>x.SignalId).ToArray(),g.Sum(x=>x.Units))).ToArray();
 }
}
