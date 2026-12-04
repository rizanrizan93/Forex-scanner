using System;
using System.Collections.Generic;
using Rizan.V5;
// Only the phase gate; does not enable GrowthBrain risk scaling.
// The existing SeedController remains one-way after graduation.
static class V6PhaseGate {
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_V6_PHASE_GATE")=="1";
 static CausalPhasePolicy? policy;static DateTime lastDay=DateTime.MinValue;
 static readonly List<object> observations=new();
 public static void Reset(){policy=null;lastDay=DateTime.MinValue;observations.Clear();}
 public static bool Allow(DateTime at,double balance,double equity,double peak,int positions,int pending,bool reconciled,double goal){
  policy??=new CausalPhasePolicy(goal);
  var ready=AdaptiveGrowthBrain.V6Readiness(at);
  var input=new PhaseObservation(at,balance,equity,peak,positions,pending,reconciled,ready.Ready,ready.LastClosed);
  var decision=policy.Step(input);
  if(at.Date!=lastDay||decision.Phase==CapitalPhase.Growth){observations.Add(new{Input=input,Decision=decision});lastDay=at.Date;}
  return decision.Phase==CapitalPhase.Growth&&decision.AllowNewRisk;
 }
 public static object Audit()=>new{Enabled,Observations=observations};
 public static void SelfTest(){
  var t=new DateTime(2020,1,1,0,0,0,DateTimeKind.Utc);
  var p=new CausalPhasePolicy(2500);
  PhaseDecision Step(DateTime d,DateTime m,bool ready)=>p.Step(new PhaseObservation(d,3000,3000,3000,0,0,true,ready,m));
  if(Step(t,t,false).Phase!=CapitalPhase.Seed)throw new Exception("V6_COLD_START");
  if(Step(t.AddDays(1),t.AddDays(1),true).QualifiedEvidence!=0)throw new Exception("V6_FUTURE_EVIDENCE");
  for(int i=2;i<=4;i++){
   var d=t.AddDays(i);var z=Step(d,d.AddDays(-1),true);
   if(z.QualifiedEvidence!=i-1||z.Phase!=(i==4?CapitalPhase.Growth:CapitalPhase.Seed))throw new Exception("V6_DISTINCT_MATURED_EVIDENCE");
  }
  Console.WriteLine("PASS V6_PHASE_GATE cold start, strictly mature evidence, distinct evidence days");
 }
}
