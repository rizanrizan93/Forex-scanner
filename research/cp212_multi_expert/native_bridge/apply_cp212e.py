#!/usr/bin/env python3
"""Apply opt-in CP212E admission bridge to verified CP198C native replay source."""
from pathlib import Path
import sys, shutil
root=Path(sys.argv[1]); nr=root/'native_replay'
def edit(path,old,new):
    s=path.read_text()
    if s.count(old)!=1: raise RuntimeError((path.name,old[:100],s.count(old)))
    path.write_text(s.replace(old,new))
shutil.copy2(Path(__file__).with_name('Cp212Admission.cs'),nr/'Cp212Admission.cs')
p=nr/'SeedController.cs'
edit(p,'public IEnumerable<DateTime> SignalTimes=>tape.Keys;', 'public bool HasSignalAt(DateTime at)=>tape.ContainsKey(at); public IEnumerable<DateTime> SignalTimes=>tape.Keys;')
p=nr/'Replay.cs'
edit(p,'if(args.Length==1&&args[0]=="--filter-selftest")','if(args.Length==1&&args[0]=="--cp212e-selftest"){Cp212Admission.SelfTest();return;}\nif(args.Length==1&&args[0]=="--filter-selftest")')
edit(p,'readonly SeedController seed;readonly XauAddonController addon;', 'readonly Cp212Admission cp212=new();readonly SeedController seed;readonly XauAddonController addon;')
old='   foreach(var l in legs){bool has=l.IsXau?hx:he;'
new='''   string? cp212Symbol=null;
   if(Environment.GetEnvironmentVariable("RESEARCH_CP212_ADMISSION")=="1"&&!seed.GrowthEnabled){
    bool idle=host.Positions.Count==0&&legs.All(l=>!l.Active&&l.Basket==null&&l.Acks.Count==0)&&!addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true&&host.Btc?.ResearchFaulted!=true&&host.PortfolioReady&&host.NoForeignExposure();
    var candidates=new List<Cp212Admission.Candidate>();
    if(idle&&!seed.HasSignalAt(at)){
     if(cfg.Xau&&hx&&xt.Signals.TryGetValue(at,out var xp)){var x=(X.Signal)xp.Signal;if(x.Side==1?xr.BuyOk:xr.SellOk)candidates.Add(new("XAUUSD",x.Side,x.Origin));}
     if(cfg.Eur&&he&&et.Signals.TryGetValue(at,out var ep)){var e=(E.Signal)ep.Signal;candidates.Add(new("EURUSD",e.Side,e.AsiaExtra?"ASIA":"CORE"));}
     if(cfg.Btc&&hb&&bt.TryGetValue(at,out var bp))candidates.Add(new("BTCUSD",bp.Side,bp.Origin));
    }
    cp212Symbol=cp212.Select(at,Math.Min(host.Account.Balance,host.Account.Equity),idle,seed.GrowthEnabled,seed.HasSignalAt(at),candidates);
   }
   foreach(var l in legs){bool has=l.IsXau?hx:he;'''
edit(p,old,new)
edit(p,'if((seed.GrowthEnabled||(AdaptiveGrowthBrain.HybridEnabled&&hasSignal', 'if((seed.GrowthEnabled||cp212Symbol==l.Symbol||(AdaptiveGrowthBrain.HybridEnabled&&hasSignal')
edit(p,'))))&&EarlyAllows(l.Symbol)&&l.Basket==null&&hasSignal', '))))&&(EarlyAllows(l.Symbol)||cp212Symbol==l.Symbol)&&l.Basket==null&&hasSignal')
edit(p,'if(seed.GrowthEnabled&&!seed.Active&&EarlyAllows("BTCUSD")&&hb&&cfg.Btc', 'if((seed.GrowthEnabled||cp212Symbol=="BTCUSD")&&!seed.Active&&(EarlyAllows("BTCUSD")||cp212Symbol=="BTCUSD")&&hb&&cfg.Btc')
edit(p,'seed.Manage(host.Server.TimeInUtc);if((!AdaptiveGrowthBrain.HybridEnabled&&Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")!="1")', 'seed.Manage(host.Server.TimeInUtc);if((Environment.GetEnvironmentVariable("RESEARCH_CP212_ADMISSION")!="1"&&!AdaptiveGrowthBrain.HybridEnabled&&Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")!="1")')
# Growth-native basket management remains active independent of admission. BTC Manage unchanged.
edit(p,'  Summary=new{cfg,','  cp212.Finish();\n  Summary=new{cfg,')
print('CP212E_PATCH_APPLIED')
