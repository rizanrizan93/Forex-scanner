using Rizan.Virtual.API;
using Rizan.Virtual.API.Internals;
using System.Text.Json;
using Rizan.CTrader;

// Research-only, disconnected virtual-broker state. Never apply to a
// broker-connected primary, never infer financial receipts, never call order
// methods during restore. Native controllers and pending intents are separate.
internal static class F3mPaperWalletCheckpoint
{
    static readonly string[] Instruments={"EURUSD","XAUUSD","BTCUSD"};
    internal sealed record Contract(string Symbol,double Bid,double Ask,double Leverage,
        double? PipSize,double? PipValue,double? TickSize,double? Minimum,double? Maximum,double? Step,double? LongRatio,double? ShortRatio);
    internal sealed record OpenPosition(DateTime EntryTime,string Symbol,string Label,string Comment,
        int Id,double Units,double Entry,TradeType Side,double? Sl,double? Tp,double Commission,double Swap,double Net);
    internal sealed record Settlement(DateTime EntryTime,DateTime ClosingTime,string Symbol,string Label,string Comment,
        long Id,double Units,double Entry,double Exit,TradeType Side,double Gross,double EntryFee,double ExitFee,double Swap,double Net);
    internal sealed record Checkpoint(int Version,string VirtualWalletId,DateTime Boundary,DateTime Clock,string Asset,
        AccountType Kind,double Leverage,double Balance,double Equity,double Margin,
        int Requests,int Closes,double LastVolume,double FeeFactor,double ExtraSlip,double ExtraFee,double ReturnVolumeFactor,
        bool Reject,bool FailProtection,bool FailClose,string SymbolName,
        Contract[] Contracts,OpenPosition[] Open,Settlement[] Closed,bool BrokerObserved=false);
    static Contract Capture(Symbol s)=>new(s.Name,s.Bid,s.Ask,s.Leverage,s.BrokerPipSize,s.BrokerPipValue,
        s.BrokerTickSize,s.BrokerMinimum,s.BrokerMaximum,s.BrokerStep,s.CheckpointMargin()?.LongRatio,s.CheckpointMargin()?.ShortRatio);
    static bool KnownSymbol(string name)=>Instruments.Contains(name,StringComparer.Ordinal);
    static bool ValidTime(DateTime time,DateTime boundary)=>time.Kind==DateTimeKind.Utc&&time<=boundary;
    static bool Positive(double? x)=>!x.HasValue||double.IsFinite(x.Value)&&x.Value>0;
    static bool Numbers(params double[] a)=>a.All(double.IsFinite);
    static bool Side(TradeType s)=>s is TradeType.Buy or TradeType.Sell;
    static void RequirePaper(Robot wallet)
    {
        // Primary callbacks are installed by the actual cBot. Even a partial
        // connection is disallowed. Pure virtual symbol margin configuration
        // must be reconstructed and checked separately before production use.
        if(wallet.BrokerMark!=null||wallet.BrokerOpen!=null||wallet.BrokerClose!=null||wallet.BrokerModify!=null||
            wallet.Account.IsLive||wallet.PendingOrders.Count!=0)
            throw new InvalidDataException("PAPER_WALLET_NOT_DISCONNECTED");
        foreach(var s in Instruments)_=wallet.Symbols.GetSymbol(s).CheckpointMargin();
    }
    internal static Checkpoint Export(Robot w,string id,DateTime boundary,F3mBrokerRecoveryAnchor.State? anchor=null)
    {
        RequirePaper(w);
        var c=new Checkpoint(1,id,boundary,w.Server.TimeInUtc,w.Account.Asset.Name,w.Account.AccountType,
            w.Account.PreciseLeverage,w.Account.Balance,w.Account.Equity,w.Account.Margin,w.Requests,w.Closes,
            w.LastVolume,w.FeeFactor,w.ExtraSlip,w.ExtraFee,w.ReturnVolumeFactor,w.Reject,w.FailProtection,w.FailClose,w.SymbolName,
            Instruments.Select(s=>Capture(w.Symbols.GetSymbol(s))).ToArray(),
            w.Positions.Select(p=>new OpenPosition(p.EntryTime,p.SymbolName,p.Label,p.Comment,p.Id,p.VolumeInUnits,
                p.EntryPrice,p.TradeType,p.StopLoss,p.TakeProfit,p.Commissions,p.Swap,p.NetProfit)).ToArray(),
            w.History.Select(h=>new Settlement(h.EntryTime,h.ClosingTime,h.SymbolName,h.Label,h.Comment,h.PositionId,
                h.VolumeInUnits,h.EntryPrice,h.ExitPrice,h.TradeType,h.GrossProfit,h.Commissions,h.ExitCommission,h.Swap,h.NetProfit)).ToArray(),anchor!=null);
        Validate(c,id,boundary,anchor);
        return c;
    }
    static void Validate(Checkpoint c,string id,DateTime boundary,F3mBrokerRecoveryAnchor.State? anchor)
    {
        if(c==null||c.Version!=1||c.BrokerObserved!=(anchor!=null)||string.IsNullOrWhiteSpace(id)||c.VirtualWalletId!=id||c.Boundary!=boundary||
            boundary.Kind!=DateTimeKind.Utc||!ValidTime(c.Clock,boundary)||c.Asset!="USD"||c.Kind!=AccountType.Hedged||
            !KnownSymbol(c.SymbolName)||!Numbers(c.Leverage,c.Balance,c.Equity,c.Margin,c.LastVolume,c.FeeFactor,c.ExtraSlip,c.ExtraFee,c.ReturnVolumeFactor)||
            c.Leverage<=0||c.Margin<0||c.LastVolume<0||c.FeeFactor<=0||c.ReturnVolumeFactor<=0||
            c.Requests<0||c.Closes<0||c.Contracts==null||c.Open==null||c.Closed==null||
            c.Contracts.Length!=Instruments.Length||!c.Contracts.Select(s=>s.Symbol).SequenceEqual(Instruments))
            throw new InvalidDataException("PAPER_WALLET_HEADER");
        var bySymbol=new Dictionary<string,Contract>();
        foreach(var s in c.Contracts)
        {
            if(!Numbers(s.Bid,s.Ask,s.Leverage)||s.Bid<=0||s.Ask<s.Bid||s.Leverage<=0||
                !Positive(s.LongRatio)||!Positive(s.ShortRatio)||s.LongRatio.HasValue!=s.ShortRatio.HasValue||!Positive(s.PipSize)||!Positive(s.PipValue)||!Positive(s.TickSize)||!Positive(s.Minimum)||!Positive(s.Maximum)||!Positive(s.Step)||
                s.Minimum.HasValue&&s.Maximum.HasValue&&s.Minimum>s.Maximum)
                throw new InvalidDataException("PAPER_WALLET_CONTRACT");
            bySymbol.Add(s.Symbol,s);
        }
        var ids=new HashSet<long>();
        double pnl=0,margin=0;
        foreach(var p in c.Open)
        {
            if(p==null||!bySymbol.TryGetValue(p.Symbol,out var s)||!ValidTime(p.EntryTime,c.Clock)||p.Id<=0||!c.BrokerObserved&&p.Id>c.Requests||
                !ids.Add(p.Id)||p.Label==null||p.Comment==null||!Side(p.Side)||!Numbers(p.Units,p.Entry,p.Commission,p.Swap,p.Net)||
                p.Units<=0||p.Entry<=0||!Positive(p.Sl)||!Positive(p.Tp))
                throw new InvalidDataException("PAPER_WALLET_OPEN_POSITION");
            pnl+=(p.Side==TradeType.Buy?1:-1)*p.Units*((p.Side==TradeType.Buy?s.Bid:s.Ask)-p.Entry);
            margin+=s.LongRatio.HasValue?p.Units*s.Ask*(p.Side==TradeType.Buy?s.LongRatio.Value:s.ShortRatio!.Value):p.Units*s.Ask/s.Leverage;
        }
        DateTime prior=default;
        foreach(var h in c.Closed)
        {
            if(h==null||!KnownSymbol(h.Symbol)||!ValidTime(h.EntryTime,c.Clock)||!ValidTime(h.ClosingTime,c.Clock)||
                h.ClosingTime<h.EntryTime||h.ClosingTime<prior||h.Id<=0||!c.BrokerObserved&&h.Id>c.Requests||!ids.Add(h.Id)||
                h.Label==null||h.Comment==null||!Side(h.Side)||!Numbers(h.Units,h.Entry,h.Exit,h.Gross,h.EntryFee,h.ExitFee,h.Swap,h.Net)||
                h.Units<=0||h.Entry<=0||h.Exit<=0)
                throw new InvalidDataException("PAPER_WALLET_SETTLEMENT");
            prior=h.ClosingTime;
        }
        // Never rewrite account values to make a failed reconciliation fit.
        // The arithmetic is identical to the existing virtual Mark method.
        double tolerance(double x)=>Math.Max(1e-8,Math.Abs(x)*1e-13);
        if(!c.BrokerObserved&&(c.Closed.Length>c.Closes||ids.Count>c.Requests||
            Math.Abs(c.Balance+pnl-c.Equity)>tolerance(c.Equity)||Math.Abs(margin-c.Margin)>tolerance(c.Margin)))
            throw new InvalidDataException("PAPER_WALLET_MARK_MISMATCH");
        if(c.BrokerObserved){
            // The broker ledger is independent of virtual request counters and
            // virtual mark arithmetic. Exact observed financial values only.
            var b=anchor!.Broker;
            var positions=b.Positions.Select(p=>new OpenPosition(p.EntryTime,p.SymbolName,p.Label,p.Comment,p.Id,p.VolumeInUnits,
                p.EntryPrice,p.TradeType,p.StopLoss,p.TakeProfit,p.Commissions,p.Swap,p.NetProfit)).ToArray();
            var history=anchor.History.Select(h=>new Settlement(h.EntryTime,h.ClosingTime,h.SymbolName,h.Label,h.Comment,h.PositionId,
                h.VolumeInUnits,h.EntryPrice,h.ExitPrice,h.TradeType,h.GrossProfit,h.Commissions,h.ExitCommission,h.Swap,h.NetProfit)).ToArray();
            if(b.Foreign||c.Balance!=b.Balance||c.Equity!=b.Equity||c.Margin!=b.Margin||
                !c.Open.SequenceEqual(positions)||!c.Closed.SequenceEqual(history))
                throw new InvalidDataException("BROKER_PRIMARY_OBSERVATION_MISMATCH");
        }
    }
    internal static void Import(Robot w,Checkpoint c,string id,DateTime boundary,F3mBrokerRecoveryAnchor.State? anchor=null)
    {
        RequirePaper(w);Validate(c,id,boundary,anchor);
        if(w.Requests!=0||w.Closes!=0||w.Positions.Count!=0||w.History.Count!=0||
            w.Account.Asset.Name!=c.Asset||w.Account.AccountType!=c.Kind||w.Account.PreciseLeverage!=c.Leverage||
            w.FeeFactor!=c.FeeFactor||w.ExtraSlip!=c.ExtraSlip||w.ExtraFee!=c.ExtraFee||w.ReturnVolumeFactor!=c.ReturnVolumeFactor||
            w.Reject!=c.Reject||w.FailProtection!=c.FailProtection||w.FailClose!=c.FailClose||w.SymbolName!=c.SymbolName)
            throw new InvalidDataException("PAPER_WALLET_FRESH_OR_CONFIG");
        // Validate all independently configured contract geometry before mutation.
        foreach(var s in c.Contracts)
        {
            var configured=Capture(w.Symbols.GetSymbol(s.Symbol));
            if((configured with {Bid=s.Bid,Ask=s.Ask})!=s)throw new InvalidDataException("PAPER_WALLET_CONTRACT_IDENTITY");
        }
        foreach(var s in c.Contracts){var target=w.Symbols.GetSymbol(s.Symbol);target.Bid=s.Bid;target.Ask=s.Ask;}
        w.Server.TimeInUtc=c.Clock;
        w.Account.Balance=c.Balance;w.Account.Equity=c.Equity;w.Account.Margin=c.Margin;
        w.Requests=c.Requests;w.Closes=c.Closes;w.LastVolume=c.LastVolume;
        foreach(var p in c.Open)w.Positions.Add(new Position{EntryTime=p.EntryTime,SymbolName=p.Symbol,Label=p.Label,Comment=p.Comment,
            Id=p.Id,VolumeInUnits=p.Units,EntryPrice=p.Entry,TradeType=p.Side,StopLoss=p.Sl,TakeProfit=p.Tp,Commissions=p.Commission,Swap=p.Swap,NetProfit=p.Net});
        foreach(var h in c.Closed)w.History.Add(new HistoricalTrade{EntryTime=h.EntryTime,ClosingTime=h.ClosingTime,SymbolName=h.Symbol,
            Label=h.Label,Comment=h.Comment,PositionId=h.Id,VolumeInUnits=h.Units,EntryPrice=h.Entry,ExitPrice=h.Exit,TradeType=h.Side,
            GrossProfit=h.Gross,Commissions=h.EntryFee,ExitCommission=h.ExitFee,Swap=h.Swap,NetProfit=h.Net});
        // Existing lazy history indexes rebuild on the first access. No events
        // or broker methods run during import; callbacks remain externally bound.
    }
}
