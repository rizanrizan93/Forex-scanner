#!/usr/bin/env python3
"""F4C: genuine isolated native shadow opening capital, never actual adaptive wallet.
Apply after F4B to the pinned native replay source. Default $100 unchanged.
Year-start cohorts only until intra-year start gating is separately qualified.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(file,a,b):
 p=root/file;s=p.read_text();assert s.count(a)==1,(file,a,s.count(a));p.write_text(s.replace(a,b))
p=root/"native_replay/Cp220ShadowCapital.cs"
assert not p.exists()
p.write_text('''using System;
using System.Globalization;
// REPLAY-only assembly. Never added to production cBot project.
internal static class Cp220ShadowCapital {
 internal static double Parse(string? requested,bool shadow,bool adaptive){
  if(requested==null)return 100;
  if(!shadow||adaptive)throw new Exception("F4C_SHADOW_CAPITAL_NOT_AUTHORIZED");
  if(!double.TryParse(requested,NumberStyles.Float,CultureInfo.InvariantCulture,out double x)||!double.IsFinite(x)||x<=0)throw new Exception("F4C_INVALID_SHADOW_CAPITAL");
  return x;
 }
 internal static double Initial=>Parse(Environment.GetEnvironmentVariable("CP220F4_SHADOW_CAPITAL"),
  Environment.GetEnvironmentVariable("CP220F4_REFERENCE_ONLY")=="1",
  Environment.GetEnvironmentVariable("RESEARCH_CP220F_GROWTH")=="1"||Environment.GetEnvironmentVariable("RESEARCH_CP201_PORTFOLIO")=="1"||Environment.GetEnvironmentVariable("CP201_SHADOW_FILE")!=null);
 internal static void SelfTest(){
  int n=0;void T(bool ok,string msg){if(!ok)throw new Exception(msg);n++;}
  void Reject(string value,bool s,bool a){try{Parse(value,s,a);}catch(Exception){n++;return;}throw new Exception("F4C_FAIL_CLOSED");}
  T(Parse(null,false,false)==100,"F4C default wallet");
  T(Parse("500",true,false)==500,"F4C native cohort opening capital");
  T(Parse("50",true,false)==50,"F4C small cohort");
  Reject("500",false,false);Reject("500",true,true);Reject("NaN",true,false);Reject("0",true,false);Reject("-1",true,false);
  Console.WriteLine("CP220F4C PASS "+n+" fixtures");
 }
}
''')
edit("native_replay/Replay.cs",'if(args.Length==1&&args[0]=="--cp220f-selftest")','if(args.Length==1&&args[0]=="--cp220f4c-selftest"){Cp220ShadowCapital.SelfTest();return;}\nif(args.Length==1&&args[0]=="--cp220f-selftest")')
# Set the broker account before any host engines or controllers start.
edit("native_replay/Replay.cs","bd=b;bt=tb;cfg=c;xd=x;ed=e;xt=tx;et=te;host.EnableBtc", "bd=b;bt=tb;cfg=c;xd=x;ed=e;xt=tx;et=te;host.Account.Balance=host.Account.Equity=Cp220ShadowCapital.Initial;host.EnableBtc")
for a,b in [
 ("double lastCash=100;","double lastCash=Cp220ShadowCapital.Initial;"),
 ("double units=1,navPeak=100,navDD;double minimumEquity=100;","double units=1,navPeak=Cp220ShadowCapital.Initial,navDD;double minimumEquity=Cp220ShadowCapital.Initial;"),
 ("double peak=100,dd,closedPeak=100,closedDd,","double peak=Cp220ShadowCapital.Initial,dd,closedPeak=Cp220ShadowCapital.Initial,closedDd,"),
 ("double previous=100;","double previous=Cp220ShadowCapital.Initial;"),
 ("Math.Abs(100+cashFlows.Sum","Math.Abs(Cp220ShadowCapital.Initial+cashFlows.Sum"),
 ("TotalContributions=100+cashFlows.Sum","TotalContributions=Cp220ShadowCapital.Initial+cashFlows.Sum"),
 ("TradingPnl=host.Account.Balance-100-cashFlows.Sum","TradingPnl=host.Account.Balance-Cp220ShadowCapital.Initial-cashFlows.Sum")]:
 edit("native_replay/Replay.cs",a,b)
for f in ("SeedController.cs","XauAddonController.cs"):
 edit("native_replay/"+f,"double peak=100,dd;","double peak=Cp220ShadowCapital.Initial,dd;")
edit("native_replay/ReplayDiagnostics.cs","double peak=100,maxDD,","double peak=Cp220ShadowCapital.Initial,maxDD,")
edit("native_replay/ReplaySizing.cs","balance=peak=100;","balance=peak=global::Cp220ShadowCapital.Initial;")
edit("native_replay/ReplaySizing.cs","InitialCash=100,","InitialCash=global::Cp220ShadowCapital.Initial,")
edit("native_replay/AdaptiveGrowthBrain.cs","admissions.Clear();peak=100;","admissions.Clear();peak=Cp220ShadowCapital.Initial;")
edit("native_replay/V3NativeAudit.cs","peak=100;lastDay=","peak=Cp220ShadowCapital.Initial;lastDay=")
edit("source/PortfolioHost.cs","double researchPeak=100;","double researchPeak=global::Cp220ShadowCapital.Initial;")
# No non-default shadow capital with the older selector enabled (actual adaptive wallet).
# Its exact environment flag is enforced in the runtime guard; CP201 shadow file is also forbidden.
print("CP220F4C native initial capital and accounting applied")
