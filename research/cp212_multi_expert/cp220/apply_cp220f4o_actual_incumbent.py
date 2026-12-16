#!/usr/bin/env python3
"""F4O opt-in actual-incumbent validation for G transitions.
The observed actual wallet has ONE realized cost path, never fabricated paired
returns. Use a separate causal guard with the existing 14/28/84 growth weights.
No changes to I/X/M-only transitions, actual sizing, leverage, or risk caps.
"""
import argparse
from pathlib import Path

def apply(root):
    p=root/"native_replay/Cp220GrowthSelector.cs"
    s=p.read_text()
    def edit(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError(f"anchor: {a[:160]}")
        s=s.replace(a,b,1)
    edit(' readonly Dictionary<string,int> growthPairReasons=new();', ''' readonly Dictionary<string,int> growthPairReasons=new();
 static bool ActualIncumbentEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_ACTUAL_INCUMBENT")=="1";
 record ActualMark(DateTime At,double Wallet);
 readonly List<ActualMark> actualModeMarks=new();
 int actualGuardComparisons,actualGuardBlocks,actualGuardMissing;
 readonly List<object> actualGuardRejected=new();
 // Flat actual observations, once per decision day, reset only evidence on a
 // mode change (NOT cash, equity, positions, high-water mark or donor state).
 void ObserveActual(DateTime at,double wallet,bool reset=false){
  if(!ActualIncumbentEnabled)return;
  if(reset)actualModeMarks.Clear();
  if(!double.IsFinite(wallet)||wallet<=0)return;
  if(actualModeMarks.Count==0||actualModeMarks[^1].At.Date<at.Date)actualModeMarks.Add(new(at,wallet));
  actualModeMarks.RemoveAll(x=>x.At.Date<at.Date.AddDays(-105));
 }
 static double? ActualGrowth(IEnumerable<ActualMark> marks,DateTime at){
  var prior=marks.Where(x=>x.At.Date<at.Date&&x.At.Date>=at.Date.AddDays(-100)&&double.IsFinite(x.Wallet)&&x.Wallet>0).OrderBy(x=>x.At).ToArray();
  if(prior.Length<11||prior[^1].At.Date<at.Date.AddDays(-4))return null;
  int end=prior.Length-1;
  int Anchor(int days,int min,int tol){
   int b=Array.FindLastIndex(prior,x=>x.At.Date<=prior[end].At.Date.AddDays(-days));
   return b>=0&&prior[b].At.Date>=prior[end].At.Date.AddDays(-days-tol)&&end-b>=min?b:-1;
  }
  int fast=Anchor(14,10,4);
  if(fast<0)return null;
  var hs=new[]{(fast,.50),(Anchor(28,20,7),.30),(Anchor(84,60,9),.20)}.Where(h=>h.Item1>=0).ToArray();
  return hs.Sum(h=>h.Item2*28/Math.Max(1,(prior[end].At-prior[h.Item1].At).TotalDays)*Math.Log(prior[end].Wallet/prior[h.Item1].Wallet))/hs.Sum(h=>h.Item2);
 }
 static bool ActualGuardBlock(string incumbent,Score next,double? observed,bool enabled)=>
  enabled&&(incumbent=="G"||next.Mode=="G")&&observed.HasValue&&observed.Value>0&&
  (next.N<=observed.Value+.025||next.S<=observed.Value+.025);''')
    edit('  if(!Enabled||FixedGrowthAll||!idle||at.Date==lastDay)return;',
         '''  if(!Enabled||FixedGrowthAll||!idle||at.Date==lastDay)return;
  ObserveActual(at,wallet);''')
    edit('   InitialMode=Mode=BootstrapChoice(true,btcReady);',
         '   InitialMode=Mode=BootstrapChoice(true,btcReady);ObserveActual(at,wallet,true);')
    edit('  if(best==Mode){challenger=null;return;}',
         '''  if(best==Mode){challenger=null;return;}
  if(ActualIncumbentEnabled&&(Mode=="G"||best=="G")){
   var next=a.Single(s=>s.Mode==best);
   var observed=ActualGrowth(actualModeMarks,at);
   if(!observed.HasValue)actualGuardMissing++;
   else{
    actualGuardComparisons++;
    if(ActualGuardBlock(Mode,next,observed,true)){
     actualGuardBlocks++;
     actualGuardRejected.Add(new{At=at,From=Mode,To=best,Wallet=wallet,ActualGrowth=observed,ChallengerN=next.N,ChallengerS=next.S});
     challenger=null;return;
    }
   }
  }''')
    edit('Mode=best;lastSwitch=at;challenger=null;',
         'Mode=best;ObserveActual(at,wallet,true);lastSwitch=at;challenger=null;')
    edit('IndependentGEnabled,CoverageAuditEnabled,GrowthPairReasons=growthPairReasons,',
         '''IndependentGEnabled,CoverageAuditEnabled,GrowthPairReasons=growthPairReasons,
 ActualIncumbentEnabled,ActualGuardComparisons=actualGuardComparisons,ActualGuardBlocks=actualGuardBlocks,
 ActualGuardMissing=actualGuardMissing,ActualGuardRejected=actualGuardRejected,''')
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");','''  var actualMarks=Enumerable.Range(0,100).Select(i=>new ActualMark(t.AddDays(i-100),100*Math.Exp(i*.005))).ToArray();
  var actual=ActualGrowth(actualMarks,t);
  T(actual.HasValue&&Math.Abs(actual.Value-.14)<1e-10,"F4O causal actual growth normalized");
  T(ActualGrowth(actualMarks.Append(new ActualMark(t,1e99)).Append(new ActualMark(t.AddDays(1),1e99)),t)==actual,"F4O current/future observation ignored");
  T(ActualGrowth(actualMarks.TakeLast(5),t)==null,"F4O insufficient episode evidence");
  var actualNext=new Score("X",.15,.16,.04,.04,.1,100,100,t.AddDays(-1),14);
  T(ActualGuardBlock("G",actualNext,actual,true),"F4O protects productive actual G from weak paired challenger");
  T(!ActualGuardBlock("G",actualNext with{N=.20,S=.20},actual,true),"F4O allows stronger paired challenger");
  T(!ActualGuardBlock("I",actualNext,actual,true),"F4O I/X/M-only selection unchanged");
  T(!ActualGuardBlock("G",actualNext,actual,false)&&!ActualGuardBlock("G",actualNext,null,true),"F4O opt-in and missing observation behavior");
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    p.write_text(s)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    apply(p.parse_args().source)
