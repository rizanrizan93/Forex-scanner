"""Research-only integration. Apply after the pinned V8 and shadow router overlays."""
from pathlib import Path
import shutil,sys
d=Path(sys.argv[1]);src=Path(__file__).resolve().parent
shutil.copy2(src/'IncumbentContractRouter.cs',d/'native_replay/IncumbentContractRouter.cs')
p=d/'native_replay/Replay.cs'
s=p.read_text()
def once(old,new):
 global s
 assert s.count(old)==1,(old,s.count(old))
 s=s.replace(old,new)
a=' var engine=new Simulation(scenario,xdata,edata,xtape,etape,bdata,profile.AddBtcBullCompression?ResearchBtc.MergeCompression(btape,btcCompression):btape);var result=engine.Run();'
once(a,''' if(IncumbentContractRouter.Enabled&&(profiles.Length!=1||path.Length!=1))throw new Exception("CONTRACT_ROUTER_REQUIRES_SINGLE_CASE");
 IncumbentContractRouter.Build(xdata,edata,xtape,etape,RP.C,args[2]);
 if(IncumbentContractRouter.Enabled&&Environment.GetEnvironmentVariable("RESEARCH_CONTRACT_ROUTER_EXPORT_ONLY")=="1")return;
'''+a+'IncumbentContractRouter.Finish();')
a='l.EntryBalance=host.Account.Balance;l.Call("PrepareBasket",point.Signal,phaseTime);'
once(a,'''if(IncumbentContractRouter.Enabled){
       if(l.Acks.Count>0||host.Positions.Any(p=>p.SymbolName==l.Symbol))throw new Exception("CONTRACT_ROUTER_ACTIVE_BASKET_MUTATION_BLOCKED");
       IncumbentContractRouter.Apply(l.Symbol,at,!l.IsXau||((X.Signal)point.Signal).Origin==EntryFamilies.Incumbent);
      }
      '''+a)
p.write_text(s)
print("INCUMBENT_CONTRACT_ROUTER_PATCH_APPLIED")
