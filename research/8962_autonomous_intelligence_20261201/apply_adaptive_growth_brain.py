"""Research-only overlay, after V8, seed buffer, BTC H4, capacity, XAU swing and shadow router patches."""
from pathlib import Path
import shutil,sys
d=Path(sys.argv[1]);src=Path(__file__).resolve().parent
shutil.copy2(src/'AdaptiveGrowthBrain.cs',d/'native_replay/AdaptiveGrowthBrain.cs')
def patch(p,old,new,n=1):
 s=p.read_text();assert s.count(old)==n,(p,old,s.count(old));p.write_text(s.replace(old,new))
p=d/'native_replay/EarlyRiskPolicy.cs'
patch(p,'int bit=symbol=="EURUSD"?1:symbol=="XAUUSD"?2:symbol=="BTCUSD"?4:0;',
'''double adaptive=AdaptiveGrowthBrain.Factor(symbol,at);
  int bit=symbol=="EURUSD"?1:symbol=="XAUUSD"?2:symbol=="BTCUSD"?4:0;''')
patch(p,'return 1;\n  var prior=h.Where','return adaptive;\n  var prior=h.Where')
patch(p,'return prior.Length==look&&prior.Count(x=>x.Pnl>0)/(double)look<threshold?factor:1;',
'return adaptive*(prior.Length==look&&prior.Count(x=>x.Pnl>0)/(double)look<threshold?factor:1);')
p=d/'native_replay/Replay.cs'
patch(p,'if(args.Length==1&&args[0]=="--early-risk-selftest"){EarlyRiskPolicy.SelfTest();return;}',
'if(args.Length==1&&args[0]=="--adaptive-growth-selftest"){AdaptiveGrowthBrain.SelfTest();return;}\nif(args.Length==1&&args[0]=="--early-risk-selftest"){EarlyRiskPolicy.SelfTest();return;}')
old=' var engine=new Simulation(scenario,xdata,edata,xtape,etape,bdata,profile.AddBtcBullCompression?ResearchBtc.MergeCompression(btape,btcCompression):btape);var result=engine.Run();'
patch(p,old,''' if(AdaptiveGrowthBrain.Enabled&&(profiles.Length!=1||path.Length!=1))throw new Exception("GROWTH_BRAIN_SINGLE_CASE_REQUIRED");
 var selectedBtc=profile.AddBtcBullCompression?ResearchBtc.MergeCompression(btape,btcCompression):btape;
 AdaptiveGrowthBrain.Build(xdata,edata,bdata,xtape,etape,selectedBtc,args[2],profile.EndYear??profile.Year);
 if(AdaptiveGrowthBrain.Enabled&&Environment.GetEnvironmentVariable("RESEARCH_GROWTH_BRAIN_EXPORT_ONLY")=="1")return;
 var engine=new Simulation(scenario,xdata,edata,xtape,etape,bdata,selectedBtc);var result=engine.Run();AdaptiveGrowthBrain.Finish();''')
patch(p,'void Observe(){host.Mark();','void Observe(){host.Mark();AdaptiveGrowthBrain.Observe(host.Server.TimeInUtc,host.Account.Equity,seed.GrowthEnabled);')
patch(p,'host.Mark();host.Btc?.Manage(phaseTime);RecordBtc();','host.Mark();AdaptiveGrowthBrain.Observe(phaseTime,host.Account.Equity,seed.GrowthEnabled);host.Btc?.Manage(phaseTime);RecordBtc();')
# Native new-basket admission only. Existing queue management and exits never blocked.
patch(p,'l.EntryBalance=host.Account.Balance;l.Call("PrepareBasket",point.Signal,phaseTime);',
'if(!AdaptiveGrowthBrain.Allow(l.Symbol,phaseTime))continue;\n      l.EntryBalance=host.Account.Balance;l.Call("PrepareBasket",point.Signal,phaseTime);')
patch(p,'bt.TryGetValue(at,out var bs)&&BtcResearchFilter.Allow(bs))host.Btc?.Enter(bs,host.Server.TimeInUtc);',
'bt.TryGetValue(at,out var bs)&&BtcResearchFilter.Allow(bs)&&AdaptiveGrowthBrain.Allow("BTCUSD",host.Server.TimeInUtc))host.Btc?.Enter(bs,host.Server.TimeInUtc);')
# Do not close added XAU baskets for handoff when the new entry has been paused.
# A pause must not force an unexpected exit or change open stops.
patch(p,'if(l.IsXau&&l.Basket!=null&&ResearchXau.IsAdded',
'if(l.IsXau&&l.Basket!=null&&(!AdaptiveGrowthBrain.Enabled||AdaptiveGrowthBrain.Factor(l.Symbol,phaseTime)>0)&&ResearchXau.IsAdded')
print("ADAPTIVE_GROWTH_BRAIN_PATCH_APPLIED")
