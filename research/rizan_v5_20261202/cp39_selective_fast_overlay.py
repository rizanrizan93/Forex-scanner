"""CP39 research-only selective STATIC08 de-risk and recovered margin reserve.
Apply after CP37 causal activation overlay. Exact anchors, fail closed.
"""
import argparse,shutil
from pathlib import Path
def edit(p,a,b):
 s=p.read_text()
 if s.count(a)!=1:raise ValueError(("CP39_ANCHOR",p.name,a[:160],s.count(a)))
 p.write_text(s.replace(a,b))
p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("--fixture-project",type=Path,required=True);a=p.parse_args()
n=a.root/'native_replay';s=a.root/'source'
helper=r'''
using System;
namespace Rizan.V5;
public static class CP39Policy {
 public static bool IsFast(string mode)=>mode is "STATIC08_FAST10" or "STATIC08_FAST15";
 public static double Cap(string mode,double dd){
  if(!IsFast(mode))throw new ArgumentException("CP39_UNKNOWN_MODE");
  if(!double.IsFinite(dd)||dd<0||dd>1)return 0;
  double start=mode=="STATIC08_FAST10"?.10:.15;
  return Math.Clamp(.08-.04*Math.Clamp((dd-start)/.10,0,1),.04,.08);
 }
 // Additional incremental margin limit, not a promise of future capacity.
 public static double Reserve(double existing,double balance,double equity,double used){
  if(!double.IsFinite(existing)||!double.IsFinite(balance)||!double.IsFinite(equity)||!double.IsFinite(used)||existing<0||balance<=0||equity<=0||used<0)return 0;
  return Math.Min(existing,Math.Max(0,.25*Math.Min(balance,equity)-used));
 }
}
'''
fixture=r'''
int cp39Before=checks;
foreach(var cp39Mode in new[]{"STATIC08_FAST10","STATIC08_FAST15"}){
 double cp39Previous=.08,cp39Start=cp39Mode=="STATIC08_FAST10"?.10:.15;
 for(int i=0;i<=10000;i++){
  double cp39Dd=i/10000d,cp39Cap=CP39Policy.Cap(cp39Mode,cp39Dd);
  Check(cp39Cap>=.04&&cp39Cap<=.08&&cp39Cap<=cp39Previous+1e-12,"CP39 monotone bound");
  if(cp39Dd<=cp39Start)Check(cp39Cap==.08,"CP39 exact STATIC08 before trigger");
  if(cp39Dd>=cp39Start+.10)Check(Math.Abs(cp39Cap-.04)<1e-12,"CP39 defensive floor");
  cp39Previous=cp39Cap;
 }
 Check(CP39Policy.Cap(cp39Mode,double.NaN)==0,"CP39 invalid mark");
}
var cp39Rng=new Random(39122026);
for(int i=0;i<20000;i++){
 double cp39E=10000*cp39Rng.NextDouble()+1,cp39B=10000*cp39Rng.NextDouble()+1,cp39Used=4000*cp39Rng.NextDouble(),cp39Orig=4000*cp39Rng.NextDouble();
 double cp39New=CP39Policy.Reserve(cp39Orig,cp39B,cp39E,cp39Used);
 Check(cp39New>=0&&cp39New<=cp39Orig,"CP39 never increases recovered budget");
 if(cp39New>0)Check(cp39Used+cp39New<=.25*Math.Min(cp39B,cp39E)+1e-8,"CP39 incremental reserve");
 Check(CP39Policy.Reserve(cp39Orig,cp39B,cp39E,cp39Used+10)<=cp39New,"CP39 used margin monotone");
}
Check(CP39Policy.Reserve(100,100,100,double.NaN)==0,"CP39 invalid margin");
Check(CP39Policy.Reserve(100,100,100,25)==0,"CP39 block full reserve");
Reject(()=>CP39Policy.Cap("UNKNOWN",0),"CP39 invalid mode");
Console.WriteLine($"PASS CP39 selective-fast reserve assertions={checks-cp39Before}");
'''
(n/'CP39Policy.cs').write_text(helper)
shutil.copy2(n/'CP39Policy.cs',a.fixture_project/'CP39Policy.cs')
f=n/'CP33DynamicSymbol.cs'
edit(f,'  "PORTFOLIO10"=>"PORTFOLIO10","ACCEL10"=>"ACCEL10","ACCEL10_FAST"=>"ACCEL10_FAST",','  "PORTFOLIO10"=>"PORTFOLIO10","ACCEL10"=>"ACCEL10","ACCEL10_FAST"=>"ACCEL10_FAST",\n  "STATIC08_FAST10"=>"STATIC08_FAST10","STATIC08_FAST15"=>"STATIC08_FAST15",')
edit(f,'  double start=mode=="DYN_EARLY"?.05:.10,end=mode=="DYN_EARLY"?.20:.30;','  if(CP39Policy.IsFast(mode))return CP39Policy.Cap(mode,dd);\n  double start=mode=="DYN_EARLY"?.05:.10,end=mode=="DYN_EARLY"?.20:.30;')
shutil.copy2(f,a.fixture_project/f.name)
f=n/'V5ReplayGate.cs'
edit(f,'  Rizan.Portfolio.CP34BExecution.ValidateFull(cp33DynamicFactor);','''  Rizan.Portfolio.CP34BExecution.ValidateFull(cp33DynamicFactor);
  if(CP39Policy.IsFast(cp33DynamicFactor)&&(!DiagnosticWallet.Enabled||Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN")!="0.40"))
   throw new ArgumentException("CP39_REQUIRES_ISOLATED_MARGIN40");''')
f=n/'CP34BExecution.cs'
edit(f,' internal static bool FullReference=>FullMode!="OFF";',''' internal static bool ReserveEnabled {
  get {var x=Environment.GetEnvironmentVariable("RESEARCH_CP39_RESERVE")??"0";
   return x switch{"0"=>false,"1"=>true,_=>throw new ArgumentException("CP39_INVALID_RESERVE_FLAG")};}
 }
 internal static void ValidateReserve(){
  if(ReserveEnabled&&(!Enabled||CapMode!="LOW"||FullReference||!global::Rizan.V5.DiagnosticWallet.Enabled||
     Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN")!="0.40"||Environment.GetEnvironmentVariable("RESEARCH_CP34A_HEADROOM")=="1"))
    throw new ArgumentException("CP39_RESERVE_REQUIRES_ISOLATED_LOW");
 }
 internal static double MarginLimit(string origin,double existing,double balance,double equity,double used)=>
  ReserveEnabled&&IsRecovered(origin)?global::Rizan.V5.CP39Policy.Reserve(existing,balance,equity,used):existing;
 internal static bool FullReference=>FullMode!="OFF";''')
f=n/'ResearchBtc.cs'
edit(f,'CP34BExecution.ValidateCap();','CP34BExecution.ValidateCap();CP34BExecution.ValidateReserve();')
f=s/'BtcEngine.cs'
edit(f,'*BatchMarginFraction-BatchMargin());while(lo<hi)','*BatchMarginFraction-BatchMargin());cap=CP34BExecution.MarginLimit(state.EntryOrigin,cap,Account.Balance,Account.Equity,Account.Margin);while(lo<hi)')
with (a.fixture_project/'Program.cs').open('a') as f:f.write(fixture)
print("CP39_SELECTIVE_FAST_RESERVE_APPLIED")
