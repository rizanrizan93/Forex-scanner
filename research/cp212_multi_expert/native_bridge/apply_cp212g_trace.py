#!/usr/bin/env python3
"""CP212G optional native provenance sidecar. Apply AFTER original CP212E patch.
Research only: does not change admission, orders, sizing, exits or receipt schema.
One profile/path/cost per process; use a new CP212G_TRACE_FILE for each arm.
Trace rows are attempts, NOT executed/qualified evidence. Pair only with native
settled receipt, order ledger, same signal identity and pinned input/profile hashes.
"""
from pathlib import Path
import sys

p = Path(sys.argv[1]) / "native_replay" / "Replay.cs"
s = p.read_text()
def edit(old, new):
    global s
    if s.count(old) != 1:
        raise RuntimeError(("CP212G_ANCHOR", old[:110], s.count(old)))
    s = s.replace(old, new)

edit("readonly Cp212Admission cp212=new();readonly SeedController seed;",
     """readonly Cp212Admission cp212=new();
 readonly string? cp212gTracePath=Environment.GetEnvironmentVariable("CP212G_TRACE_FILE");
 readonly List<object> cp212gAttempts=new();
 void Cp212gAttempt(string symbol,int side,string origin,DateTime tapeUtc,DateTime signalUtc,bool selected){
  if(string.IsNullOrEmpty(cp212gTracePath))return;
  cp212gAttempts.Add(new{Symbol=symbol,Side=side,Origin=origin,TapeUtc=tapeUtc,SignalUtc=signalUtc,
   DecisionUtc=host.Server.TimeInUtc,Balance=host.Account.Balance,Equity=host.Account.Equity,
   Wallet=Math.Min(host.Account.Balance,host.Account.Equity),SelectedByAdmission=selected,
   NativeGrowth=seed.GrowthEnabled,Idle=host.Positions.Count==0&&legs.All(l=>!l.Active&&l.Basket==null&&l.Acks.Count==0)&&!addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true&&host.Btc?.ResearchFaulted!=true&&host.PortfolioReady&&host.NoForeignExposure()});
 }
 void Cp212gFinish(){
  if(string.IsNullOrEmpty(cp212gTracePath))return;
  using var f=new FileStream(cp212gTracePath,FileMode.CreateNew,FileAccess.Write);
  JsonSerializer.Serialize(f,new{Schema="CP212G_ATTEMPTS_V1",Scenario=cfg.Name,Cost=cfg.Cost,Attempts=cp212gAttempts});
 }
 readonly SeedController seed;""")
edit('l.EntryBalance=host.Account.Balance;l.Call("PrepareBasket",point.Signal,phaseTime);',
     '''if(!string.IsNullOrEmpty(cp212gTracePath)){
       if(l.IsXau){var g=(X.Signal)point!.Signal;Cp212gAttempt(l.Symbol,g.Side,g.Origin,at,g.AtUtc,cp212Symbol==l.Symbol);}
       else{var g=(E.Signal)point!.Signal;Cp212gAttempt(l.Symbol,g.Side,g.AsiaExtra?"ASIA":"CORE",at,g.AtUtc,cp212Symbol==l.Symbol);}
      }
      l.EntryBalance=host.Account.Balance;l.Call("PrepareBasket",point.Signal,phaseTime);''')
edit('))host.Btc?.Enter(bs,host.Server.TimeInUtc);RecordBtc();',
     ''')){
    if(!string.IsNullOrEmpty(cp212gTracePath))Cp212gAttempt("BTCUSD",bs.Side,bs.Origin,at,at,cp212Symbol=="BTCUSD");
    host.Btc?.Enter(bs,host.Server.TimeInUtc);
   }RecordBtc();''')
edit("  cp212.Finish();", "  cp212.Finish();Cp212gFinish();")
# Write only after all exact anchors have succeeded.
p.write_text(s)
print("CP212G_TRACE_PATCH_APPLIED; NOT A FINANCIAL REPLAY")
