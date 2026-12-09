"""CP135A isolated native XAU SELL specialist, exact frozen Bear R3 gate.
Preserve original XAU BUY, EUR, BTC, seed and native execution. No position-sizing change.
R3 admission is a distinct frozen strategy variant; test replacement, not outcome deletion."""
import pathlib,sys,shutil
p=pathlib.Path(sys.argv[1])/'native_replay'
bear=pathlib.Path(sys.argv[2])
shutil.copy2(bear/'NativeBearAdmission.cs',p/'NativeBearAdmission.cs')
r=p/'Replay.cs';s=r.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
edit('if(args.Length==1&&args[0]=="--early-risk-selftest")','if(args.Length==1&&args[0]=="--bear-selftest"){NativeBearAdmission.SelfTest();return;}\nif(args.Length==1&&args[0]=="--early-risk-selftest")')
edit('var engine=new Simulation(scenario,xdata,edata,xtape,etape,bdata,selectedBtc);','''var xauSelected=xtape;
 if(NativeBearAdmission.Enabled){
  if(NativeBearAdmission.Mode!="drawdown")throw new Exception("CP135A_REQUIRES_FROZEN_DRAWDOWN_VARIANT");
  var daily=NativeBearAdmission.Build(NativeBearAdmission.Aggregate(xdata.Rows));
  var selected=xtape.Signals.Where(p=>((X.Signal)p.Value.Signal).Side>0||NativeBearAdmission.Allowed(daily,p.Key)).ToDictionary(p=>p.Key,p=>p.Value);
  if(xtape.Signals.Any(p=>((X.Signal)p.Value.Signal).Side>0&&!selected.ContainsKey(p.Key)))throw new Exception("CP135A_BUY_CHANGED");
  int oldSell=xtape.Signals.Count(p=>((X.Signal)p.Value.Signal).Side<0),newSell=selected.Count(p=>((X.Signal)p.Value.Signal).Side<0);
  Console.Error.WriteLine($"CP135A_XAU_SELL_GATE original={oldSell} selected={newSell} BUY={selected.Count-newSell}");
  xauSelected=new Tape(selected,xtape.Confirmations);
 }
 var engine=new Simulation(scenario,xdata,edata,xauSelected,etape,bdata,selectedBtc);''')
# Keep native handoff semantics for selected source signals; disallowed source signals cannot index filtered tape.
edit('ResearchXau.IsOriginal(at)&&phaseTime','ResearchXau.IsOriginal(at)&&xt.Signals.ContainsKey(at)&&phaseTime')
r.write_text(s)
print("CP135A_R3_XAU_SELL_ONLY_PATCH_APPLIED")
