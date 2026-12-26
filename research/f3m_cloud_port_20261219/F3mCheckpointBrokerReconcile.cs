using V=Rizan.Virtual.API;
namespace Rizan.CTrader;

// Reconcile a real post-recovery observation, before READY. Cash flows and
// completed protective exits remain broker receipts, not synthetic settlements.
internal static class F3mCheckpointBrokerReconcile{
    static void Need(bool ok,string code){if(!ok)throw new InvalidDataException(code);}
    static bool SamePosition(V.Position a,V.Position b)=>
        a.Id==b.Id&&a.SymbolName==b.SymbolName&&a.Label==b.Label&&a.Comment==b.Comment&&
        a.EntryTime==b.EntryTime&&a.TradeType==b.TradeType&&a.EntryPrice==b.EntryPrice&&
        a.VolumeInUnits==b.VolumeInUnits&&a.StopLoss==b.StopLoss&&a.TakeProfit==b.TakeProfit;
    static bool FullClose(V.Position p,V.HistoricalTrade h)=>
        p.Id==h.PositionId&&p.SymbolName==h.SymbolName&&p.Label==h.Label&&p.TradeType==h.TradeType&&
        p.EntryTime==h.EntryTime&&p.VolumeInUnits==h.VolumeInUnits&&h.ClosingTime>=p.EntryTime;
    internal static void Validate(BrokerState prior,BrokerState current,DateTime nativeClock,IReadOnlySet<long> booked){
        Need(prior!=null&&current!=null&&!prior.Foreign&&!current.Foreign&&
             current.Observed>=prior.Observed&&current.Observed>=nativeClock&&
             double.IsFinite(current.Balance)&&double.IsFinite(current.Equity)&&double.IsFinite(current.Margin)&&current.Margin>=0,
             "CHECKPOINT_RECONCILE_CURRENT_OBSERVATION");
        var old=prior.Positions.ToDictionary(x=>x.Id);
        var actual=current.Positions.ToDictionary(x=>x.Id);
        var freshHistory=current.Closed.Where(x=>!booked.Contains(x.PositionId)).ToArray();
        Need(freshHistory.Select(x=>x.PositionId).Distinct().Count()==freshHistory.Length,"CHECKPOINT_RECONCILE_HISTORY_DUPLICATE");
        foreach(var p in actual.Values){
            Need(old.TryGetValue(p.Id,out var previous)&&SamePosition(previous,p),"CHECKPOINT_RECONCILE_UNEXPECTED_OR_CHANGED_POSITION");
            Need(!freshHistory.Any(h=>h.PositionId==p.Id),"CHECKPOINT_RECONCILE_PARTIAL_CLOSE");
        }
        foreach(var p in old.Values.Where(x=>!actual.ContainsKey(x.Id))){
            Need(freshHistory.Count(h=>FullClose(p,h))==1,"CHECKPOINT_RECONCILE_MISSING_CLOSE_RECEIPT");
        }
        foreach(var h in freshHistory){
            Need(h.PositionId>0&&old.TryGetValue((int)h.PositionId,out var p)&&!actual.ContainsKey(p.Id)&&
                 FullClose(p,h)&&h.ClosingTime<=current.Observed,"CHECKPOINT_RECONCILE_UNEXPECTED_HISTORY");
        }
    }
}
