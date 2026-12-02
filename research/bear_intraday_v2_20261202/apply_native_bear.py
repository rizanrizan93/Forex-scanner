from pathlib import Path
import sys,shutil
p=Path(sys.argv[1])/'native_replay';r=p/'Replay.cs';s=r.read_text()
shutil.copy2(Path(__file__).with_name('NativeBearAdmission.cs'),p/'NativeBearAdmission.cs')
def once(a,b):
 global s
 if s.count(a)!=1:raise RuntimeError((a,s.count(a)))
 s=s.replace(a,b)
once('if(args.Length==1&&args[0]=="--early-risk-selftest")','if(args.Length==1&&args[0]=="--bear-selftest"){NativeBearAdmission.SelfTest();return;}\nif(args.Length==1&&args[0]=="--early-risk-selftest")')
once('var engine=new Simulation(scenario,xdata,edata,xtape,etape,bdata,selectedBtc);','''if(NativeBearAdmission.Enabled&&profile.Seed!=null)throw new Exception("NATIVE_BEAR_REQUIRES_ISOLATED_GROWTH_ONLY");
 var bear=NativeBearAdmission.Filter(xdata,edata,bdata,xtape,etape,selectedBtc,args[2]);
 var engine=new Simulation(scenario,xdata,edata,bear.Xau,bear.Eur,bdata,bear.Btc);''')
r.write_text(s)
print('NATIVE_BEAR_PATCH_APPLIED')
