#!/usr/bin/env python3
"""CP220F growth branch on exact CP205C source. Retain native I/X/M states and execution.
Port CP220D lifecycle as opt-in; growth pilot may run native host only to measure donor geometry."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);src=Path(__file__).resolve().parent
def edit(file,a,b):
 p=root/file;s=p.read_text();assert s.count(a)==1,(file,a,s.count(a));p.write_text(s.replace(a,b))
for n,d in [('Cp220GrowthSelector.cs','native_replay'),('UnifiedCore.cs','source'),('Coordinator.cs','source'),('Cp220Execution.cs','native_replay'),('Cp220Tests.cs','native_replay'),('Cp220CoordinatorTests.cs','native_replay')]:
 p=root/d/n;assert not p.exists();shutil.copyfile(src/n,p)
edit("source/Coordinator.cs","readonly IExpertAdapter[] adapters;","readonly List<IExpertAdapter> adapters;")
edit("source/Coordinator.cs","adapters=source.ToArray();","adapters=source.ToList();")
edit("source/Coordinator.cs","!=adapters.Length)","!=adapters.Count)")
edit("source/Coordinator.cs"," public void ReplaceEvidence",''' public void Register(IExpertAdapter adapter){
  lock(sync){
   if(adapters.Any(a=>a.Identity==adapter.Identity))throw new ArgumentException("DUPLICATE_ADAPTER");
   adapters.Add(adapter);
  }
 }
 public void ReplaceEvidence''')
p=root/"native_replay/Replay.cs";s=p.read_text()
assert s.count("portfolioSelector.Mode")==4
s=s.replace("portfolioSelector.Mode","ActiveMode")
assert s.count("!portfolioSelector.Enabled")==1
s=s.replace("!portfolioSelector.Enabled","!portfolioSelector.Enabled&&!growthSelector.Enabled")
p.write_text(s)
edit("native_replay/Replay.cs","readonly CP201PortfolioSelector portfolioSelector=new();",'''readonly CP201PortfolioSelector portfolioSelector=new();
 readonly Cp220GrowthSelector growthSelector=new();
 string ActiveMode=>growthSelector.Enabled?growthSelector.Mode:portfolioSelector.Mode;
 void AdvanceExperts(DateTime at,double wallet,bool idle){if(growthSelector.Enabled){if(portfolioSelector.Enabled)throw new Exception("CP220F_TWO_SELECTORS");growthSelector.Advance(at,wallet,idle);}else portfolioSelector.Advance(at,wallet,idle);}''')
edit("native_replay/Replay.cs","portfolioSelector.Advance(at,Math.Min(host.Account.Balance,host.Account.Equity),","AdvanceExperts(at,Math.Min(host.Account.Balance,host.Account.Equity),")
edit("native_replay/Replay.cs",'if(args.Length==1&&args[0]=="--cp201-selftest")','if(args.Length==1&&args[0]=="--cp220f-selftest"){Cp220GrowthSelector.SelfTest();return;}\nif(args.Length==1&&args[0]=="--cp220-selftest"){Cp220Tests.Run();return;}\nif(args.Length==1&&args[0]=="--cp220b-selftest"){Cp220CoordinatorTests.Run();return;}\nif(args.Length==1&&args[0]=="--cp201-selftest")')
edit("native_replay/Replay.cs","var engine=new Simulation(scenario,","Cp220Execution.Reset();\n var engine=new Simulation(scenario,")
edit("native_replay/Replay.cs","void Observe(){host.Mark();","void Observe(){host.Mark();Cp220Execution.Observe(host);")
edit("native_replay/Replay.cs","PortfolioSelectorAudit=portfolioSelector.Audit(),HybridAudit=","PortfolioSelectorAudit=portfolioSelector.Audit(),CP220F=growthSelector.Audit(),CP220D=Cp220Execution.Report(host),HybridAudit=")
edit("source/PortfolioHost.cs","return ExecuteMarketOrder(side,symbol,units,label,sl,tp,comment);}",''' 
#if REPLAY
 global::Cp220Execution.Before(this,side,symbol,units,label,sl);
 try{
  var result=ExecuteMarketOrder(side,symbol,units,label,sl,tp,comment);
  global::Cp220Execution.After(this,side,symbol,units,label,result);
  return result;
 }catch{global::Cp220Execution.Uncertain();throw;}
#else
 return ExecuteMarketOrder(side,symbol,units,label,sl,tp,comment);
#endif
 }''')
print("CP220F portfolio selector + opt-in native lifecycle applied")
