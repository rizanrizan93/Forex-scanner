"""Replay-only capacity preflight and order-activity telemetry.
Default off. Uses SIMULATOR contract, never claims real broker verification.
AUDIT observes; ENFORCE rejects noncompliant new orders before sending.
Existing close/protect paths remain enabled.
"""
from pathlib import Path
import sys
d=Path(sys.argv[1])
p=d/'source/PortfolioHost.cs'
s=p.read_text()
anchor='    internal TradeResult Send(TradeType side,string symbol,double units,string label,double sl,double tp,string comment)'
if s.count(anchor)!=1:raise RuntimeError('SEND_ANCHOR')
s=s.replace(anchor,'''#if REPLAY
    static bool CapacityAuditEnabled=>Environment.GetEnvironmentVariable("RESEARCH_CAPACITY_AUDIT")=="1"||CapacityEnforce;
    static bool CapacityEnforce=>Environment.GetEnvironmentVariable("RESEARCH_CAPACITY_ENFORCE")=="1";
    readonly System.Collections.Generic.Queue<DateTime> capacityActions=new();
    readonly System.Collections.Generic.Dictionary<string,long> capacityDenials=new();
    long capacityChecks,capacityWouldReject,capacityActualBlocked,capacityActionCount;
    int capacityMax24h;
    void ResearchCapacityActivity(){
       if(!CapacityAuditEnabled)return;
       var now=Server.TimeInUtc;
       while(capacityActions.Count>0&&capacityActions.Peek()<=now.AddHours(-24))capacityActions.Dequeue();
       capacityActions.Enqueue(now);capacityActionCount++;
       capacityMax24h=Math.Max(capacityMax24h,capacityActions.Count);
    }
    internal bool ResearchCapacityPreflight(TradeType side,string symbol,double units,double sl){
       if(!CapacityAuditEnabled)return true;
       capacityChecks++;
       var sym=Symbols.GetSymbol(symbol);
       double equity=Account.Equity,balance=Account.Balance,reference=Math.Min(equity,balance);
       var c=new Rizan.Research.V3.BrokerContract(true,sym.VolumeInUnitsMin,sym.VolumeInUnitsMax,sym.VolumeInUnitsStep,null,null,null);
       // Other-symbol pending reservations; the current request belongs to its own planned queue.
       double otherRisk=Engines.Where(e=>e.Instrument!=symbol).Sum(e=>e.PendingRisk);
       double otherMargin=Engines.Where(e=>e.Instrument!=symbol).Sum(e=>e.PendingMargin);
       double reserve=symbol=="BTCUSD"?sym.Ask*.0012:symbol=="XAUUSD"?.16:.00004;
       double value=sym.PipValue/sym.PipSize;
       double riskUnit=value*(Math.Abs(sl)*sym.PipSize+reserve);
       double feeUnit=symbol=="BTCUSD"?sym.Ask*.0005:symbol=="XAUUSD"?.03:.00003;
       double slip=symbol=="BTCUSD"?sym.Ask*.0001:symbol=="XAUUSD"?.10:.00001;
       double costUnit=value*(sym.Ask-sym.Bid+slip)+feeUnit;
       var snap=new Rizan.Research.V3.BrokerSnapshot(Server.TimeInUtc,equity,balance,Account.Margin,Account.FreeMargin,
          otherMargin,otherRisk,GuardOpenRisk(),Positions.Where(x=>x.SymbolName==symbol).Sum(x=>x.VolumeInUnits),Positions.Count,0,
          capacityActions.Count,0);
       double rb=reference>0?SharedRiskBudget(reference)/reference:0;
       double mb=reference>0?Math.Min(.5,SharedMarginBudget(reference)/reference):0;
       var q=Rizan.Research.V3.BrokerCapacity.Admit(Server.TimeInUtc,c,snap,units,riskUnit,costUnit,rb,mb,1,0,
          v=>sym.GetEstimatedMargin(side,v),TimeSpan.FromSeconds(1));
       string? reason=!q.Allowed?q.Reason:q.Units+Math.Max(1e-8,sym.VolumeInUnitsStep*1e-8)<units?"REQUEST_REQUIRES_RESIZE":null;
       if(reason==null)return true;
       capacityWouldReject++;capacityDenials[reason]=capacityDenials.GetValueOrDefault(reason)+1;
       if(CapacityEnforce){capacityActualBlocked++;return false;}return true;
    }
    internal object ResearchCapacityV4Audit()=>new{Enabled=CapacityAuditEnabled,Enforce=CapacityEnforce,Checks=capacityChecks,WouldReject=capacityWouldReject,ActualBlocked=capacityActualBlocked,Reasons=capacityDenials,ActionCount=capacityActionCount,MaxActionsRolling24h=capacityMax24h,AccountPositionCap=(int?)null,Contract="SIMULATOR_SYMBOL_CONTRACT_NOT_BROKER_CERTIFIED",ActivityScope="send/protect/close wrapper calls; not broker-confirmed movements"};
#endif
'''+anchor)
old='if(_runtimeStorageFault)throw new InvalidOperationException("STORAGE_GUARD_NEW_ENTRIES_BLOCKED");return ExecuteMarketOrder(side,symbol,units,label,sl,tp,comment);'
new='''if(_runtimeStorageFault)throw new InvalidOperationException("STORAGE_GUARD_NEW_ENTRIES_BLOCKED");
#if REPLAY
        if(!ResearchCapacityPreflight(side,symbol,units,sl))return new TradeResult{IsSuccessful=false,Error="RESEARCH_CAPACITY_V4"};
        ResearchCapacityActivity();
#endif
        return ExecuteMarketOrder(side,symbol,units,label,sl,tp,comment);'''
if s.count(old)!=1:raise RuntimeError('SEND_BODY')
s=s.replace(old,new)
for old,new in [
 ('return ModifyPosition(p,sl,tp,type);','''\n#if REPLAY
        ResearchCapacityActivity();
#endif
        return ModifyPosition(p,sl,tp,type);'''),
 ('return ClosePosition(p);','''\n#if REPLAY
        ResearchCapacityActivity();
#endif
        return ClosePosition(p);''')]:
 if s.count(old)!=1:raise RuntimeError(('WRAPPER',old,s.count(old)))
 s=s.replace(old,new)
p.write_text(s)
p=d/'native_replay/Replay.cs';s=p.read_text()
a='ResearchAdmissionAudit=host.ResearchAdmissionAudit(),'
if s.count(a)!=1:raise RuntimeError('RECEIPT_ANCHOR')
p.write_text(s.replace(a,a+'ResearchCapacityV4Audit=host.ResearchCapacityV4Audit(),'))
print('RESEARCH_CAPACITY_V4_OVERLAY_APPLIED; simulator only; default off')
