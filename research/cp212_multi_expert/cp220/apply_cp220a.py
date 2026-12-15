#!/usr/bin/env python3
"""Apply only to original CP200 snapshot; no change to native trading decisions."""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]); src=Path(__file__).resolve().parent
for name,folder in [('UnifiedCore.cs','source'),('Cp220NativeAudit.cs','native_replay'),('Cp220Tests.cs','native_replay')]:
 p=root/folder/name
 assert not p.exists()
 shutil.copyfile(src/name,p)
def edit(file,a,b):
 p=root/file;s=p.read_text()
 assert s.count(a)==1,(file,a,s.count(a))
 p.write_text(s.replace(a,b))
edit('native_replay/Replay.cs','if(args.Length==1&&args[0]=="--cp198-selftest")','if(args.Length==1&&args[0]=="--cp220-selftest"){Cp220Tests.Run();return;}\nif(args.Length==1&&args[0]=="--cp198-selftest")')
edit('native_replay/Replay.cs','var engine=new Simulation(scenario,','Cp220NativeAudit.Reset();if(Cp220NativeAudit.Enabled&&(profile.Seed!=null||profile.EarlyMask!=2||profile.EarlyThreshold<1e90||way!=\'B\'))throw new Exception("CP220_AUDIT_REQUIRES_CP200_ISOLATED");\n var engine=new Simulation(scenario,')
edit('native_replay/Replay.cs','void Observe(){host.Mark();','void Observe(){host.Mark();Cp220NativeAudit.Observe(host);')
edit('native_replay/Replay.cs','HybridAudit=AdaptiveGrowthBrain.HybridAudit(),SeedAudit=','HybridAudit=AdaptiveGrowthBrain.HybridAudit(),CP220Audit=Cp220NativeAudit.Report(),SeedAudit=')
edit('source/PortfolioHost.cs','return ExecuteMarketOrder(side,symbol,units,label,sl,tp,comment);}', '\n#if REPLAY\n global::Cp220NativeAudit.BeforeSend(this,side,symbol,units,label,sl);\n#endif\n return ExecuteMarketOrder(side,symbol,units,label,sl,tp,comment);}')
print('CP220A exact native audit adapter applied')
