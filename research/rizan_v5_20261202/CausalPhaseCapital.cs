using System;
namespace Rizan.V5;
public enum CapitalPhase{Seed,Growth,Recovery,Halted}
public sealed record PhaseObservation(DateTime At,double Balance,double Equity,double Peak,int Positions,int Pending,bool Reconciled,bool Ready,DateTime MaturedAt);
public sealed record PhaseDecision(CapitalPhase Phase,bool AllowNewRisk,bool Drain,string Reason,int QualifiedEvidence);
public sealed class CausalPhasePolicy {
 readonly double goal;CapitalPhase phase=CapitalPhase.Seed;DateTime lastAt=DateTime.MinValue,lastDay=DateTime.MinValue,lastMatured=DateTime.MinValue;
 int qualified;bool draining;
 public CausalPhasePolicy(double goal){if(!double.IsFinite(goal)||goal<=0)throw new ArgumentException("GOAL");this.goal=goal;}
 PhaseDecision Result(bool allow,bool drain,string reason)=>new(phase,allow,drain,reason,qualified);
 public PhaseDecision Step(PhaseObservation a){
  if(phase==CapitalPhase.Halted)return Result(false,a.Positions>0,"HALTED");
  if(a.At<lastAt||!a.Reconciled||!double.IsFinite(a.Balance)||!double.IsFinite(a.Equity)||!double.IsFinite(a.Peak)||a.Balance<0||a.Equity<0||a.Peak<=0||a.Equity>a.Peak||a.Positions<0||a.Pending<0)return Result(false,false,"INVALID_OR_UNRECONCILED");
  lastAt=a.At;double dd=1-a.Equity/a.Peak;bool flat=a.Positions==0&&a.Pending==0;
  if(a.Equity<=0||dd>=.50){phase=CapitalPhase.Halted;return Result(false,!flat,"HARD_HALT");}
  if(phase==CapitalPhase.Growth&&(dd>=.30||Math.Min(a.Balance,a.Equity)<.75*goal))draining=true;
  if(draining){
   if(!flat)return Result(false,true,"DRAIN_BEFORE_RECOVERY");
   phase=CapitalPhase.Recovery;draining=false;qualified=0;lastMatured=DateTime.MinValue;lastDay=a.At.Date;
   return Result(false,false,"RECOVERY");
  }
  if(phase==CapitalPhase.Growth)return Result(true,false,"GROWTH");
  bool ready=a.Ready&&a.MaturedAt<a.At.Date&&a.MaturedAt>=a.At.Date.AddDays(-30)&&dd<.20&&Math.Min(a.Balance,a.Equity)>=goal;
  if(a.At.Date!=lastDay){
   lastDay=a.At.Date;
   if(!ready)qualified=0;
   else if(a.MaturedAt>lastMatured){lastMatured=a.MaturedAt;qualified++;}
  }
  if(ready&&qualified>=3&&flat){phase=CapitalPhase.Growth;return Result(true,false,"QUALIFIED_HANDOFF");}
  // Recovery policy does not authorize new exposure until certified.
  return Result(phase==CapitalPhase.Seed,false,ready?"WAIT_DISTINCT_EVIDENCE":"WAIT_CAPITAL_OR_EDGE");
 }
}
public sealed record AllocationEvidence(DateTime Available,DateTime LastClosed,int Samples,double Long,double Short,bool Decay,int Regime,double Novelty);
public static class AdaptiveCapitalBudget {
 public static double Cap(double baseline,DateTime at,AllocationEvidence? e){
  if(!double.IsFinite(baseline)||baseline<=0||baseline>.10)throw new ArgumentException("BASELINE_CAP");
  // Neutral for insufficient evidence; never increases the incumbent cap.
  if(e==null||e.Available>at||e.LastClosed>=e.Available||at-e.Available>TimeSpan.FromDays(1)||e.Samples<32||!double.IsFinite(e.Long)||!double.IsFinite(e.Short)||!double.IsFinite(e.Novelty))return baseline;
  if(e.Decay||e.Long<0)return baseline*.5;
  if(e.Regime==3||e.Novelty>=4)return baseline*.75;
  return baseline;
 }
}
