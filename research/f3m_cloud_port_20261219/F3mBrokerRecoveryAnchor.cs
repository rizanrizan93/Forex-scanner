using System.Text.Json;
using V=Rizan.Virtual.API;
namespace Rizan.CTrader;

// Isolated recovery contract for existing actual broker observations; not a virtual-wallet
// reconstruction and not permission to connect execution callbacks.
// An expected anchor must come from an independently certified, append-only journal prefix.
internal static class F3mBrokerRecoveryAnchor
{
    internal sealed record Prefix(long Account,string Stream,long Sequence,string Digest,DateTime Boundary,DateTime? ObservedThrough=null);
    internal sealed record State(int Version,Prefix Identity,BrokerState Broker,V.HistoricalTrade[] History,
        long[] Booked,long[] Delivered,long[] KnownFunding,FundingCheckpoint Funding,double Peak,double MaximumDrawdown);
    static readonly string[] Symbols={"EURUSD","XAUUSD","BTCUSD"};
    static bool Finite(params double[] x)=>x.All(double.IsFinite);
    static bool Timestamp(DateTime t,DateTime cut)=>t.Kind==DateTimeKind.Utc&&t<=cut;
    static bool ValidSide(V.TradeType t)=>t is V.TradeType.Buy or V.TradeType.Sell;
    static bool OptionalPrice(double? p)=>p==null||double.IsFinite(p.Value)&&p.Value>0;
    static bool Same<T>(T a,T b)=>JsonSerializer.Serialize(a)==JsonSerializer.Serialize(b);
    static T Copy<T>(T x)=>JsonSerializer.Deserialize<T>(JsonSerializer.Serialize(x))!;
    static void Need(bool condition,string cause){if(!condition)throw new InvalidDataException(cause);}
    static void Identity(Prefix p)
    {
        Need(p!=null&&p.Account>0&&!string.IsNullOrWhiteSpace(p.Stream)&&p.Sequence>0&&p.Digest!=null&&p.Digest.Length==64&&
            p.Digest.All(c=>(c>='0'&&c<='9'||c>='a'&&c<='f'||c>='A'&&c<='F'))&&p.Boundary.Kind==DateTimeKind.Utc&&p.Boundary.Ticks%TimeSpan.TicksPerMinute==0&&
            (p.ObservedThrough==null||p.ObservedThrough.Value.Kind==DateTimeKind.Utc&&p.ObservedThrough.Value>=p.Boundary),"BROKER_CHECKPOINT_PREFIX");
    }
    internal static State Capture(Prefix certified,BrokerState cached,V.HistoricalTrade[] history,
        IEnumerable<long> booked,IEnumerable<long> delivered,IEnumerable<long> fundingIds,FundingLifecycle funding,
        double peak,double maximum)
    {
        var s=new State(1,certified,Copy(cached),Copy(history),booked.OrderBy(x=>x).ToArray(),
            delivered.OrderBy(x=>x).ToArray(),fundingIds.OrderBy(x=>x).ToArray(),funding.ExportCheckpoint(),peak,maximum);
        Validate(s,certified);return s;
    }
    internal static FundingLifecycle Validate(State s,Prefix independentlyCertified)
    {
        Identity(independentlyCertified);
        Need(s!=null&&s.Version==1&&s.Identity==independentlyCertified,"BROKER_CHECKPOINT_PREFIX_MISMATCH");
        var b=s.Broker;
        Need(b!=null&&Timestamp(b.Observed,independentlyCertified.ObservedThrough??independentlyCertified.Boundary)&&
            Finite(b.Balance,b.Equity,b.Margin,b.EquityPeak,b.MaximumDrawdown,b.StopOutLevel,s.Peak,s.MaximumDrawdown)&&
            b.Margin>=0&&b.StopOutLevel>=0&&b.EquityPeak>=0&&b.MaximumDrawdown>=0&&s.Peak>=b.EquityPeak&&
            s.MaximumDrawdown>=b.MaximumDrawdown&&s.Peak>=Math.Max(0,b.Equity)&&
            b.Positions!=null&&b.Closed!=null&&b.Quotes!=null&&s.History!=null&&s.Booked!=null&&s.Delivered!=null&&s.KnownFunding!=null,
            "BROKER_CHECKPOINT_OBSERVATION");
        var funding=FundingLifecycle.ImportCheckpoint(s.Funding);
        Need(s.Funding.LastObservation<=b.Observed&&s.Funding.LastObservation<=(s.Identity.ObservedThrough??s.Identity.Boundary),"BROKER_CHECKPOINT_FUNDING_CLOCK");
        var fundIds=s.Funding.BaselineIds.Concat(s.Funding.Seen.Select(x=>x.Id)).ToHashSet();
        Need(fundIds.SetEquals(s.KnownFunding)&&fundIds.Count==s.KnownFunding.Length,"BROKER_CHECKPOINT_FUNDING_IDENTITIES");
        foreach(var receipt in b.CashFlows??Array.Empty<ExternalCashFlow>()){
            Need(receipt!=null&&funding.HasSeen(receipt.Id)&&s.Funding.Seen.Any(x=>x==receipt),"BROKER_CHECKPOINT_CASH_RECEIPT");
        }
        var hist=new Dictionary<long,V.HistoricalTrade>();
        foreach(var h in s.History){
            Need(h!=null&&h.PositionId>0&&Symbols.Contains(h.SymbolName)&&h.Label!=null&&h.Comment!=null&&
                Timestamp(h.EntryTime,b.Observed)&&Timestamp(h.ClosingTime,b.Observed)&&h.ClosingTime>=h.EntryTime&&ValidSide(h.TradeType)&&
                Finite(h.VolumeInUnits,h.EntryPrice,h.ExitPrice,h.GrossProfit,h.Commissions,h.ExitCommission,h.Swap,h.NetProfit)&&
                h.VolumeInUnits>0&&h.EntryPrice>0&&h.ExitPrice>0&&hist.TryAdd(h.PositionId,h),"BROKER_CHECKPOINT_HISTORY");
        }
        Need(hist.Keys.ToHashSet().SetEquals(s.Booked)&&hist.Count==s.Booked.Length&&
            hist.Keys.ToHashSet().SetEquals(s.Delivered)&&hist.Count==s.Delivered.Length,"BROKER_CHECKPOINT_HISTORY_IDENTITIES");
        var closedIds=new HashSet<long>();
        foreach(var h in b.Closed)
            Need(h!=null&&closedIds.Add(h.PositionId)&&hist.TryGetValue(h.PositionId,out var recorded)&&Same(h,recorded),"BROKER_CHECKPOINT_CLOSED_RECEIPT");
        var openIds=new HashSet<int>();var labels=new HashSet<string>(StringComparer.Ordinal);
        foreach(var p in b.Positions){
            Need(p!=null&&Symbols.Contains(p.SymbolName)&&!string.IsNullOrWhiteSpace(p.Label)&&p.Comment!=null&&
                p.Id>0&&openIds.Add(p.Id)&&labels.Add(p.Label)&&Timestamp(p.EntryTime,b.Observed)&&ValidSide(p.TradeType)&&
                Finite(p.VolumeInUnits,p.EntryPrice,p.Commissions,p.Swap,p.NetProfit)&&p.VolumeInUnits>0&&p.EntryPrice>0&&
                OptionalPrice(p.StopLoss)&&OptionalPrice(p.TakeProfit),"BROKER_CHECKPOINT_POSITION");
            // The existing history delivery key is PositionId. A partial closure
            // shares that key and needs reconciliation before a fast restore.
            Need(!hist.ContainsKey(p.Id),"BROKER_CHECKPOINT_PARTIAL_CLOSE_UNSUPPORTED");
        }
        var quoteSymbols=new HashSet<string>();
        foreach(var q in b.Quotes)
            Need(q!=null&&Symbols.Contains(q.Symbol)&&quoteSymbols.Add(q.Symbol)&&Timestamp(q.At,b.Observed)&&
                Finite(q.Bid,q.Ask)&&q.Bid>0&&q.Ask>=q.Bid,"BROKER_CHECKPOINT_QUOTE");
        // No virtual PnL or margin equation is applied to actual observations.
        // Any current drift, partial closes, or fresh cash must be reconciled from
        // broker observations after native replay; never modify these receipts.
        return funding;
    }
}
