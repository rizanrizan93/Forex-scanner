#!/usr/bin/env python3
"""CP220E: replay-only paired standalone shadow diagnostic gate after CP220D."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);src=Path(__file__).resolve().parent
shutil.copyfile(src/"Cp220ShadowBook.cs",root/"native_replay/Cp220ShadowBook.cs")
def edit(file,a,b):
 p=root/file;s=p.read_text();assert s.count(a)==1,(file,a,s.count(a));p.write_text(s.replace(a,b))
edit("native_replay/Replay.cs",'if(args.Length==1&&args[0]=="--cp220b-selftest")','if(args.Length==1&&args[0]=="--cp220e-selftest"){Cp220ShadowBook.SelfTest();return;}\nif(args.Length==1&&args[0]=="--cp220b-selftest")')
edit("native_replay/Replay.cs","Cp220Execution.Reset();","Cp220Execution.Reset();Cp220ShadowBook.Reset();")
edit("native_replay/Replay.cs","CP220D=Cp220Execution.Report(host),SeedAudit=","CP220D=Cp220Execution.Report(host),CP220E=Cp220ShadowBook.Report(),SeedAudit=")
edit("native_replay/Cp220NativeIntents.cs","double PerRisk,double EntryCost,double MarginUnit);","double PerRisk,double EntryCost,double MarginUnit,string Geometry);")
edit("native_replay/SeedController.cs","if(preview)return new SeedOffer(at,sym.Name,sign,p.Trend>>8,units,entry,stop,target,perRisk,entryCost,marginUnit);",'''string geometry=Cp220ShadowBook.SeedKey(p.Trend>>8,sl,tp,hold,riskIndex,risk);
   if(!Cp220ShadowBook.AllowSeed(geometry,sym.Name,sign,at,reference))continue;
   if(preview)return new SeedOffer(at,sym.Name,sign,p.Trend>>8,units,entry,stop,target,perRisk,entryCost,marginUnit,geometry);''')
edit("native_replay/Cp220NativeIntents.cs","if(feasible.Length>1)rotate=!rotate;",'''if(feasible.Length>1){
   if(s!=null&&b!=null&&Cp220ShadowBook.PreferXau(s.Geometry,s.Symbol,s.Side,b.Origin,b.Side,at,Math.Min(w.Balance,w.Equity)))preferred=feasible.Single(i=>i.Contract.Expert=="CP200_XAU");
   rotate=!rotate;
  }''')
print("CP220E native exact contract shadow gate applied")
