#!/usr/bin/env python3
"""CP220D: actual order lifecycle, REPLAY ONLY. Apply after CP220C."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);src=Path(__file__).resolve().parent
shutil.copyfile(src/"Cp220Execution.cs",root/"native_replay/Cp220Execution.cs")
def edit(file,a,b):
 p=root/file;s=p.read_text();assert s.count(a)==1,(file,a,s.count(a));p.write_text(s.replace(a,b))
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
edit("native_replay/Replay.cs","Cp220NativeIntents.Reset(profile,way);",'''Cp220NativeIntents.Reset(profile,way);
 Cp220Execution.Reset();
 if(Cp220Execution.Enabled&&(!Cp220NativeIntents.Enabled||way!='B'))throw new Exception("CP220D_REQUIRES_NATIVE_INTENT_MODE");''')
edit("native_replay/Replay.cs","Cp220NativeIntents.Mark(host);","Cp220NativeIntents.Mark(host);Cp220Execution.Observe(host);")
edit("native_replay/Replay.cs","CP220C=Cp220NativeIntents.Report(),SeedAudit=","CP220C=Cp220NativeIntents.Report(),CP220D=Cp220Execution.Report(host),SeedAudit=")
edit("source/PortfolioHost.cs"," return ExecuteMarketOrder(side,symbol,units,label,sl,tp,comment);}",'''#if REPLAY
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
print("CP220D exact native send and settlement anchors applied")
