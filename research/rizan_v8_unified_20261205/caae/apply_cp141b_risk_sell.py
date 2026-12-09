"""CP141B reversible XAU SELL admission selector. Research-only; no execution or sizing changes."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/'native_replay'
(root/'CaaeRiskSellSelector.cs').write_text(r'''using System;
using System.Collections.Generic;
using System.Linq;
using X=Rizan.Portfolio.Xau;
static class CaaeRiskSellSelector {
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CAAE_DD_SELL")=="1";
 static List<NativeBearAdmission.Decision> daily=new();
 static List<object> changes=new();
 static bool r3;
 static int checks,denials;
 public static void Configure(Data d){
  if(!Enabled)return;
  if(NativeBearAdmission.Mode!="drawdown")throw new Exception("CAAE_DD_REQUIRES_R3_DRAWDOWN");
  daily=NativeBearAdmission.Build(NativeBearAdmission.Aggregate(d.Rows));
  changes.Clear();r3=false;checks=denials=0;
 }
 static bool Next(bool previous,double dd)=>previous?dd>.25:dd>=.35;
 public static void Observe(DateTime at,double peak,double equity,bool growth){
  if(!Enabled||!growth)return;
  if(!double.IsFinite(peak)||!double.IsFinite(equity)||peak<=0)throw new Exception("CAAE_DD_INVALID_EQUITY");
  double dd=Math.Max(0,1-equity/Math.Max(peak,equity));
  bool next=Next(r3,dd);
  if(next==r3)return;
  r3=next;changes.Add(new{At=at,DD=dd,Equity=equity,R3=r3});
  Console.Error.WriteLine("CAAE_DD_SELL_SWITCH "+at.ToString("O")+" DD="+dd+" R3="+r3);
 }
 public static bool Allow(X.Signal signal,DateTime at){
  if(!Enabled||!r3||signal.Side>0)return true;
  checks++;bool ok=NativeBearAdmission.Allowed(daily,at);
  if(!ok)denials++;return ok;
 }
 public static object Audit()=>new{Enabled,R3=r3,Changes=changes,Checks=checks,Denials=denials};
 public static void SelfTest(){
  bool s=false;
  foreach(var x in new[]{(.34,false),(.35,true),(.30,true),(.26,true),(.25,false),(.31,false),(.40,true),(.20,false)}){
   s=Next(s,x.Item1);if(s!=x.Item2)throw new Exception("CAAE_DD_HYSTERESIS");
  }
  Console.WriteLine("PASS CP141B reversible DD hysteresis");
 }
}
''')
p=root/'Replay.cs';s=p.read_text()
def once(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
once('if(args.Length==1&&args[0]=="--bear-selftest")','if(args.Length==1&&args[0]=="--caae-dd-selftest"){CaaeRiskSellSelector.SelfTest();return;}\nif(args.Length==1&&args[0]=="--bear-selftest")')
once('var xauSelected=xtape;\n if(NativeBearAdmission.Enabled){','var xauSelected=xtape;\n CaaeRiskSellSelector.Configure(xdata);\n if(NativeBearAdmission.Enabled&&!CaaeRiskSellSelector.Enabled){')
once('foreach(var l in legs){bool has=l.IsXau?hx:he;','if(CaaeRiskSellSelector.Enabled)CaaeRiskSellSelector.Observe(phaseTime,peak,host.Account.Equity,seed.GrowthEnabled);\n   foreach(var l in legs){bool has=l.IsXau?hx:he;')
once('ResearchXau.IsOriginal(at)&&xt.Signals.ContainsKey(at)&&phaseTime','ResearchXau.IsOriginal(at)&&xt.Signals.ContainsKey(at)&&CaaeRiskSellSelector.Allow((X.Signal)xt.Signals[at].Signal,phaseTime)&&phaseTime')
once('if(l.IsXau){var sig=(X.Signal)point.Signal;if(!(sig.Side==1?xr.BuyOk:xr.SellOk))continue;','if(l.IsXau){var sig=(X.Signal)point.Signal;if(!CaaeRiskSellSelector.Allow(sig,phaseTime))continue;if(!(sig.Side==1?xr.BuyOk:xr.SellOk))continue;')
once('ResearchAdmissionAudit=host.ResearchAdmissionAudit(),','ResearchAdmissionAudit=host.ResearchAdmissionAudit(),CaaeRiskSellAudit=CaaeRiskSellSelector.Audit(),')
p.write_text(s)
print("CP141B_REVERSIBLE_DD_SELL_PATCH_APPLIED")
