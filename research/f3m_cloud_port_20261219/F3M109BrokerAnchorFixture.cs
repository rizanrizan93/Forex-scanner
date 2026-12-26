using Rizan.CTrader;
using System.Text.Json;
using V=Rizan.Virtual.API;
internal static class F3M109BrokerAnchorFixture
{
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string name){try{a();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);}
    static T Round<T>(T c)=>JsonSerializer.Deserialize<T>(JsonSerializer.Serialize(c))!;
    internal static void Run(){
        var t=new DateTime(2026,1,5,9,0,0,DateTimeKind.Utc);
        var funding=new FundingLifecycle(new FundingBaseline(0,0,Array.Empty<long>(),t.AddMonths(-2)));
        var f1=new ExternalCashFlow(17,t.AddMonths(-2).AddMinutes(1),50,50,50);
        funding.Observe(50,f1.At,new[]{f1});
        var f2=new ExternalCashFlow(19,t.AddMonths(-1),50,98,97);
        funding.Observe(97,f2.At,new[]{f2});
        funding.Observe(94.73,t,Array.Empty<ExternalCashFlow>());
        var historical=new V.HistoricalTrade{PositionId=7912345,SymbolName="EURUSD",Label="settled",Comment="fixture",EntryTime=t.AddDays(-1),ClosingTime=t.AddMinutes(-5),
            TradeType=V.TradeType.Buy,VolumeInUnits=1000,EntryPrice=1.1,ExitPrice=1.098,Commissions=-.1,NetProfit=-2.1,GrossProfit=-2};
        var opened=new V.Position{Id=7912346,SymbolName="XAUUSD",Label="protected",Comment="fixture",EntryTime=t.AddMinutes(-2),
            TradeType=V.TradeType.Sell,VolumeInUnits=1,EntryPrice=2000,StopLoss=2010,TakeProfit=1990,Commissions=-.2,NetProfit=-3.27};
        // Synthetic broker values, intentionally not equal to virtual margin/mark formulas.
        var b=new BrokerState(98,94.73,10.34,new[]{opened},new[]{historical},false,t,
            new[]{new BrokerQuote("XAUUSD",t,2003,2003.26)},105,0.1,new[]{f2},20);
        var p=new F3mBrokerRecoveryAnchor.Prefix(123456,"fixture-bound-stream",1500,new string('a',64),t);
        var cut=F3mBrokerRecoveryAnchor.Capture(p,b,new[]{historical},new[]{historical.PositionId},
            new[]{historical.PositionId},new[]{17L,19L},funding,105,.1);
        var restored=Round(cut);var f=F3mBrokerRecoveryAnchor.Validate(restored,p);
        Check(restored.Broker.Balance==98&&restored.Broker.Equity==94.73&&restored.Broker.Margin==10.34&&
            restored.Broker.Positions.Single().Id==7912346,"checkpoint-broker-observed-not-virtual-equation");
        Check(f.NetContribution==100&&f.Observe(94.73,t,new[]{f2}).Length==0,"checkpoint-broker-deposits-no-replay");
        Check(restored.History.Single().PositionId==7912345&&restored.Booked.SequenceEqual(restored.Delivered),"checkpoint-broker-history-identities");
        Reject(()=>F3mBrokerRecoveryAnchor.Validate(restored,p with{Sequence=p.Sequence+1}),"checkpoint-broker-independent-prefix");
        Reject(()=>F3mBrokerRecoveryAnchor.Validate(restored with{KnownFunding=new[]{17L}},p),"checkpoint-broker-missing-funding-id");
        Reject(()=>F3mBrokerRecoveryAnchor.Validate(restored with{Delivered=Array.Empty<long>()},p),"checkpoint-broker-missing-delivered-id");
        Reject(()=>F3mBrokerRecoveryAnchor.Validate(restored with{Broker=restored.Broker with{CashFlows=new[]{f2 with{Amount=51}}}},p),"checkpoint-broker-changed-cash-receipt");
        Reject(()=>F3mBrokerRecoveryAnchor.Validate(restored with{Broker=restored.Broker with{Observed=t.AddSeconds(1)}},p),"checkpoint-broker-future-observation");
        var changed=Round(restored.Broker);changed.Closed[0].NetProfit=-99;
        Reject(()=>F3mBrokerRecoveryAnchor.Validate(restored with{Broker=changed},p),"checkpoint-broker-changed-history-receipt");
        changed=Round(restored.Broker);changed.Positions[0].Id=7912345;
        Reject(()=>F3mBrokerRecoveryAnchor.Validate(restored with{Broker=changed},p),"checkpoint-broker-partial-close-reconcile");
        opened.NetProfit=-999;historical.NetProfit=-999;
        Check(cut.Broker.Positions[0].NetProfit==-3.27&&cut.History[0].NetProfit==-2.1,"checkpoint-broker-capture-isolated-copy");
        Console.WriteLine("F3M_BROKER_ANCHOR_RESULT receipts=2 history=1 open=1 actualBroker=false nativePrimary=false liveQualified=false");
    }
}
