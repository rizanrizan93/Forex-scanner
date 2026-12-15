#!/usr/bin/env python3
"""CP220C native seed/CP200 pre-entry bridge, only on CP200 snapshot plus CP220A/B.
Audit mode preserves original execution; mixed is exploratory replay only."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]); src=Path(__file__).resolve().parent
shutil.copyfile(src/"Cp220NativeIntents.cs",root/"native_replay/Cp220NativeIntents.cs")
def edit(file,a,b):
 p=root/file;s=p.read_text()
 assert s.count(a)==1,(file,a,s.count(a))
 p.write_text(s.replace(a,b))
# Extract a pure preview path from the actual seed planner. Same calculation, no
# mutation of day counters, deadline, request counters, or unavailable-lot audit.
p=root/"native_replay/SeedController.cs";s=p.read_text()
a=s.index(" public void Enter(DateTime at){")
b=s.index("\n public object Audit()",a)
body=s[a:b]
assert body.count("return;")==4,body
body=body.replace(" public void Enter(DateTime at){"," SeedOffer? PlanOrEnter(DateTime at,bool preview){").replace("return;","return null;")
body=body.replace("if(at.Date!=day){day=at.Date;count=0;}if(count>=Days[c.Day])return null;","if(!preview&&at.Date!=day){day=at.Date;count=0;}if((at.Date==day?count:0)>=Days[c.Day])return null;")
body=body.replace("if(units<sym.VolumeInUnitsMin){unaffordable++;continue;}","if(units<sym.VolumeInUnitsMin){if(!preview)unaffordable++;continue;}\n   if(preview)return new SeedOffer(at,sym.Name,sign,p.Trend>>8,units,entry,stop,target,perRisk,entryCost,marginUnit);")
assert body.endswith("\n }")
body=body[:-3]+"\n  return null;\n }\n public void Enter(DateTime at)=>PlanOrEnter(at,false);\n public SeedOffer? Preview(DateTime at)=>PlanOrEnter(at,true);"
p.write_text(s[:a]+body+s[b:])
# XAU native plan helper called by PrepareBasket AND preview, preserving the actual geometry.
p=root/"source/xau/RizanRobot.cs";s=p.read_text()
a=s.index("        var side=s.Side==1 ? TradeType.Buy : TradeType.Sell;double entry=Quote(s.Side)",s.index("    private void PrepareBasket("))
b=s.index("        _state.LastSignalUtc=s.AtUtc;Changed();",a)
calc=s[a:b]
assert calc.count("ExecutionContract")==3
calc=calc.replace("ExecutionContract","execution")
helper="""    private Basket? CalculateBasket(Signal s,DateTime now,FrozenContract execution)
    {
"""+calc+"""        return b;
    }
#if REPLAY
    // No pending signal, day counter, persistence, basket or status mutation.
    internal Basket? PreviewNativeBasket(Signal s,DateTime now)
    {
        if(s.AtUtc>now||_state.Quarantined||_state.Basket!=null||_state.PendingLabel!=""||s.AtUtc<=_state.LastSignalUtc||s.AtUtc<=_state.LastRealExitUtc||now<_state.XauResumeUtc||!EntryFamilies.ValidOrigin(s.Origin)||Symbol.Ask-Symbol.Bid>1.5)return null;
        if(_state.XauDay==s.AtUtc.AddHours(7).Date&&_state.XauDaySignals>=6)return null;
        var execution=EntryFamilies.XauContract(Contract with {RiskFraction=Math.Min(Contract.RiskFraction,RiskCap),Slip=.10,CommissionPerSide=.06},s.Origin,s.Side);
        var b=CalculateBasket(s,now,execution);
        if(b!=null)RP.Buffer(b);
        return b;
    }
#endif
"""
s=s[:a]+"        var b=CalculateBasket(s,now,ExecutionContract);\n"+s[b:]
s=s.replace("    private void PrepareBasket(Signal s,DateTime now)",helper+"    private void PrepareBasket(Signal s,DateTime now)",1)
p.write_text(s)
# On the actual shared native clock, ask both controllers before PrepareBasket or seed.Enter.
edit("native_replay/Replay.cs","var engine=new Simulation(scenario,","Cp220NativeIntents.Reset(profile,way);\n var engine=new Simulation(scenario,")
edit("native_replay/Replay.cs","void Observe(){host.Mark();","void Observe(){host.Mark();Cp220NativeIntents.Mark(host);")
edit("native_replay/Replay.cs","void RecordV5(Trade t){trades.Add(t);","void RecordV5(Trade t){Cp220NativeIntents.Settled(t);trades.Add(t);")
edit("native_replay/Replay.cs","    foreach(var l in legs){bool has=l.IsXau?hx:he;",'''    string nativeAward="NATIVE";
    if(Cp220NativeIntents.Enabled&&host.Positions.Count==0&&legs.All(k=>!k.Active&&k.Basket==null&&k.Acks.Count==0)&&!addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true&&host.Btc?.ResearchFaulted!=true&&host.PortfolioReady&&host.NoForeignExposure()){
     var so=seed.Preview(at);
     X.Basket? xo=null;
     if(hx&&host.Xau!=null&&xt.Signals.TryGetValue(at,out var xp)){
      var xs=(X.Signal)xp.Signal;
      if(xs.Side==1?xr.BuyOk:xr.SellOk)xo=host.Xau.PreviewNativeBasket(xs,phaseTime);
     }
     // Before graduation, exploratory admission chooses between exact seed plan and XAU plan.
     // After graduation the original CP136A native growth routing is untouched.
     if(!seed.GrowthEnabled||!seed.Enabled||!Cp220NativeIntents.Mixed)nativeAward=Cp220NativeIntents.Choose(host,at,so,xo);
    }
    foreach(var l in legs){bool has=l.IsXau?hx:he;''')
edit("native_replay/Replay.cs","if((seed.GrowthEnabled||(AdaptiveGrowthBrain.HybridEnabled&&hasSignal","if((seed.GrowthEnabled||(Cp220NativeIntents.Mixed&&nativeAward==\"XAU\"&&l.IsXau)||(AdaptiveGrowthBrain.HybridEnabled&&hasSignal")
edit("native_replay/Replay.cs","&&EarlyAllows(l.Symbol)&&l.Basket==null&&hasSignal","&&(EarlyAllows(l.Symbol)||(Cp220NativeIntents.Mixed&&nativeAward==\"XAU\"&&l.IsXau&&!seed.GrowthEnabled))&&l.Basket==null&&hasSignal")
edit("native_replay/Replay.cs",'l.Call("PrepareBasket",point.Signal,phaseTime);if(l.Basket!=null)l.Tracked=l.Basket;', 'l.Call("PrepareBasket",point.Signal,phaseTime);if(nativeAward=="XAU"&&!seed.GrowthEnabled)Cp220NativeIntents.Prepared("XAU",at,l.Basket!=null);if(l.Basket!=null)l.Tracked=l.Basket;')
edit("native_replay/Replay.cs",'seed.Enter(at);if(seed.GrowthEnabled){addon.Manage', '''{
     // Never steal a queued or unsettled native XAU basket.
     if(!Cp220NativeIntents.Mixed||seed.GrowthEnabled||(nativeAward=="SEED"&&legs.All(k=>!k.Active&&k.Basket==null&&k.Acks.Count==0))){
      int before=host.Requests;seed.Enter(at);if(nativeAward=="SEED")Cp220NativeIntents.Prepared("SEED",at,host.Requests>before);
     }
    }if(seed.GrowthEnabled){addon.Manage''')
edit("native_replay/Replay.cs","CP220Audit=Cp220NativeAudit.Report(),SeedAudit=","CP220Audit=Cp220NativeAudit.Report(),CP220C=Cp220NativeIntents.Report(),SeedAudit=")
print("CP220C native plan adapters applied")
