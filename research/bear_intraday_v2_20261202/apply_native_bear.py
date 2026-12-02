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
# Replace accounting bases only in isolated replay, keeping off-mode at 100.
once('double lastCash=100;','double lastCash=NativeBearAdmission.Initial;')
once('units=1,navPeak=100,navDD;double minimumEquity=100;','units=1,navPeak=NativeBearAdmission.Initial,navDD;double minimumEquity=NativeBearAdmission.Initial;')
once('double peak=100,dd,closedPeak=100,','double peak=NativeBearAdmission.Initial,dd,closedPeak=NativeBearAdmission.Initial,')
once('host.BeforeMarketFill=WaitForBroker;host.CreateEngines();','host.Account.Balance=host.Account.Equity=NativeBearAdmission.Initial;host.BeforeMarketFill=WaitForBroker;host.CreateEngines();')
once('double previous=100;','double previous=NativeBearAdmission.Initial;')
once('Math.Abs(100+cashFlows.Sum','Math.Abs(NativeBearAdmission.Initial+cashFlows.Sum')
once('TotalContributions=100+cashFlows.Sum','TotalContributions=NativeBearAdmission.Initial+cashFlows.Sum')
once('TradingPnl=host.Account.Balance-100-cashFlows.Sum','TradingPnl=host.Account.Balance-NativeBearAdmission.Initial-cashFlows.Sum')
def file_once(path,a,b):
 z=path.read_text()
 if z.count(a)!=1:raise RuntimeError((str(path),a,z.count(a)))
 path.write_text(z.replace(a,b))
file_once(p/'ReplaySizing.cs','balance=peak=100;','balance=peak=global::NativeBearAdmission.Initial;')
file_once(p/'ReplaySizing.cs','InitialCash=100,','InitialCash=global::NativeBearAdmission.Initial,')
file_once(p/'ReplayDiagnostics.cs','double peak=100,','double peak=NativeBearAdmission.Initial,')
# A disallowed original signal cannot trigger a handoff or index a filtered tape.
once('ResearchXau.IsOriginal(at)&&phaseTime', 'ResearchXau.IsOriginal(at)&&xt.Signals.ContainsKey(at)&&phaseTime')
r.write_text(s)
print('NATIVE_BEAR_PATCH_APPLIED')
