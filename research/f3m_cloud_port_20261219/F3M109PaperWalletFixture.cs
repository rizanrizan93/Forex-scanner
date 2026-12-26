using Rizan.Virtual.API;
using Rizan.Virtual.API.Internals;
using System.Text.Json;

internal static class F3M109PaperWalletFixture
{
    sealed class Paper : Robot
    {
        internal TradeResult Open(string symbol,TradeType side,double units,string label,double sl,double tp)
            =>ExecuteMarketOrder(side,symbol,units,label,sl,tp,"synthetic-only");
        internal bool Modify(Position p,double sl,double tp)=>ModifyPosition(p,sl,tp,ProtectionType.Absolute).IsSuccessful;
    }
    static string Json<T>(T value)=>JsonSerializer.Serialize(value);
    static T Round<T>(T v)=>JsonSerializer.Deserialize<T>(Json(v))!;
    static void Check(bool pass,string label){if(!pass)throw new Exception(label);Console.WriteLine("PASS "+label);}
    static void Reject(Action a,string label){try{a();}catch(InvalidDataException){Check(true,label);return;}throw new Exception("EXPECTED_REJECT_"+label);}
    static readonly DateTime T=new(2025,1,6,12,0,0,DateTimeKind.Utc);
    static Paper Create(double cost)
    {
        var p=new Paper();p.Account.Balance=p.Account.Equity=1000;
        p.FeeFactor=cost;p.Server.TimeInUtc=T;
        p.Symbols.GetSymbol("BTCUSD").Leverage=50;
        Quote(p,"EURUSD",1.10,1.1001);Quote(p,"XAUUSD",2600,2600.2);Quote(p,"BTCUSD",50000,50012);
        return p;
    }
    static void Quote(Paper p,string symbol,double bid,double ask){var s=p.Symbols.GetSymbol(symbol);s.Bid=bid;s.Ask=ask;}
    static F3mPaperWalletCheckpoint.Checkpoint Export(Paper p,DateTime at)=>F3mPaperWalletCheckpoint.Export(p,"test-wallet",at);
    static void RunCost(double cost)
    {
        var full=Create(cost);
        var b=full.Open("BTCUSD",TradeType.Buy,.01,"BTC|1|0",3000,8000).Position!;
        var e=full.Open("EURUSD",TradeType.Sell,1000,"EUR|2|0",25,50).Position!;
        var x=full.Open("XAUUSD",TradeType.Buy,1,"XAU|3|0",200,500).Position!;
        Check(full.Positions.Count==3,"paper-three-assets-open-"+cost);
        full.Server.TimeInUtc=T.AddMinutes(1);Quote(full,"BTCUSD",49970,49982);Quote(full,"EURUSD",1.101,1.1011);Quote(full,"XAUUSD",2601,2601.2);
        full.Mark();Check(full.ClosePosition(x).IsSuccessful,"paper-first-history-"+cost);
        full.Server.TimeInUtc=T.AddMinutes(2);full.Mark();
        var checkpoint=Export(full,full.Server.TimeInUtc);
        Check(checkpoint.Open.Length==2&&checkpoint.Closed.Length==1&&checkpoint.Margin>0&&checkpoint.Equity<checkpoint.Balance,"paper-floating-loss-and-history-"+cost);
        var recovered=Create(cost);int callbacks=0;recovered.OnFillEvidence=(_,_)=>callbacks++;
        F3mPaperWalletCheckpoint.Import(recovered,Round(checkpoint),"test-wallet",checkpoint.Boundary);
        Check(callbacks==0&&Json(checkpoint)==Json(Export(recovered,checkpoint.Boundary)),"paper-exact-restore-no-side-effects-"+cost);
        Check(recovered.HistoryForBasket("XAUUSD","XAU|3|").Count()==1,"paper-history-index-rebuilt-"+cost);
        foreach(var p in new[]{full,recovered}){
            p.Server.TimeInUtc=T.AddMinutes(3);Quote(p,"BTCUSD",50120,50132);Quote(p,"EURUSD",1.099,1.0991);p.Mark();
            var p0=p.Positions[0];if(!p.Modify(p0,p0.EntryPrice-100,p0.EntryPrice+1000)||!p.ClosePosition(p0).IsSuccessful)throw new Exception("PAPER_SUFFIX_CLOSE");
            p.Server.TimeInUtc=T.AddMinutes(4);Quote(p,"XAUUSD",2598,2598.2);
            if(!p.Open("XAUUSD",TradeType.Sell,1,"XAU|4|0",200,500).IsSuccessful)throw new Exception("PAPER_SUFFIX_OPEN");
            p.Server.TimeInUtc=T.AddMinutes(5);p.Mark();
        }
        Check(Json(Export(full,full.Server.TimeInUtc))==Json(Export(recovered,recovered.Server.TimeInUtc)),"paper-continuation-exact-"+cost);
        Check(callbacks==2&&recovered.Positions.Max(p=>p.Id)==4,"paper-receipt-and-next-position-id-"+cost);
        Reject(()=>F3mPaperWalletCheckpoint.Import(Create(cost),checkpoint with{Equity=checkpoint.Equity+1},"test-wallet",checkpoint.Boundary),"paper-altered-equity-rejected-"+cost);
        Reject(()=>F3mPaperWalletCheckpoint.Import(Create(cost),checkpoint,"wrong-wallet",checkpoint.Boundary),"paper-wrong-wallet-rejected-"+cost);
        Reject(()=>F3mPaperWalletCheckpoint.Import(Create(cost),checkpoint with{Open=checkpoint.Open.Append(checkpoint.Open[0]).ToArray()},"test-wallet",checkpoint.Boundary),"paper-duplicate-position-rejected-"+cost);
        var broker=Create(cost);broker.BrokerOpen=(_,_,_,_,_,_,_)=>throw new Exception("NEVER_CALL_BROKER");
        Reject(()=>F3mPaperWalletCheckpoint.Import(broker,checkpoint,"test-wallet",checkpoint.Boundary),"paper-broker-connected-host-rejected-"+cost);
        var changed=Create(cost);changed.Symbols.GetSymbol("BTCUSD").Leverage=200;
        Reject(()=>F3mPaperWalletCheckpoint.Import(changed,checkpoint,"test-wallet",checkpoint.Boundary),"paper-contract-mismatch-rejected-"+cost);
        var pending=Create(cost);pending.PendingOrders.Add(new());
        Reject(()=>F3mPaperWalletCheckpoint.Export(pending,"test-wallet",T),"paper-unresolved-pending-rejected-"+cost);
        Console.WriteLine($"F3M_PAPER_WALLET_RESULT cost={cost} openAtCut={checkpoint.Open.Length} closedAtCut={checkpoint.Closed.Length} finalRequests={recovered.Requests} finalOpen={recovered.Positions.Count} finalClosed={recovered.History.Count} exact=true liveQualified=false");
    }
    internal static void Run(){RunCost(1);RunCost(2);}
}
