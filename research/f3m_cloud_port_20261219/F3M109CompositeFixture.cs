using Rizan.CTrader;
using System.Text.Json;
using System.Text.Json.Serialization;
internal static class F3M109CompositeFixture
{
    static readonly JsonSerializerOptions Options=new(){NumberHandling=JsonNumberHandling.AllowNamedFloatingPointLiterals};
    static string Json<T>(T x)=>JsonSerializer.Serialize(x,Options);
    static T Round<T>(T x)=>JsonSerializer.Deserialize<T>(Json(x),Options)!;
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string name){try{a();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);}
    static string Step(BrokerNativeEngine engine,BrokerNativeSignals signals,DateTime minute,DateTime observedClose)
    {
        // Actual source adapter + native wallets, with deterministic synthetic
        // admitted quotes, no fabricated broker input inside the recovery logic.
        var e=new Row(minute,1.1,1.1004,1.0999,1.1003,.0001,0,false,false);
        var x=new Row(minute,2000,2001,1999,2001,.26,0,true,true);
        var b=new Row(minute,40000,40030,39990,40010,20,0,false,false);
        var decisions=signals.Open(minute,e,x,b);
        var seen=minute.AddSeconds(2);
        engine.LatestBtc(signals.PreviousBtc);
        engine.Open(new(minute,seen,new(seen,x.Open,x.Open+x.Spread),new(seen,e.Open,e.Open+e.Spread),
            new(seen,b.Open,b.Open+b.Spread),signals.PreviousXau,XauSignal:decisions.Xau,EurSignal:decisions.Eur,
            BtcSignal:decisions.Btc,XauConfirmation:decisions.Confirmation),decisions.Seeds);
        engine.Tick("EURUSD",minute.AddSeconds(58),e.Close,e.Close+e.Spread);
        engine.Tick("XAUUSD",minute.AddSeconds(59),x.Close,x.Close+x.Spread);
        engine.Tick("BTCUSD",minute.AddMilliseconds(59500),b.Close,b.Close+b.Spread);
        engine.Close(observedClose);signals.Close(minute,e,x,b);
        return Json(new {decisions.Seeds,decisions.Xau,decisions.Eur,decisions.Btc,decisions.Confirmation});
    }
    internal static void Run(){
        var birth=new DateTime(2026,1,5,0,0,0,DateTimeKind.Utc);
        var daily=new F3mDailyFeed(birth);var signals=new BrokerNativeSignals(daily);
        var engine=new BrokerNativeEngine(birth,daily,50,_=>{});
        var at=birth.AddHours(9);var cut=at.AddMinutes(1);var seen=cut.AddMilliseconds(250);
        Step(engine,signals,at,seen);
        var snapshot=engine.ExportIsolatedComposite(signals,cut,seen);
        Check(snapshot.Coordinator.Shadows.Length==18&&snapshot.Coordinator.Boundary==seen&&snapshot.Signals.Boundary==cut,
            "checkpoint-composite-distinct-minutes-and-observations");
        var fresh=BrokerNativeEngine.ImportIsolatedComposite(Round(snapshot),cut,seen);
        Check(Json(snapshot)==Json(fresh.Engine.ExportIsolatedComposite(fresh.Signals,cut,seen)),"checkpoint-composite-exact");
        Reject(()=>BrokerNativeEngine.ImportIsolatedComposite(snapshot,cut,cut),"checkpoint-composite-observation-mismatch");
        Reject(()=>engine.ExportIsolatedComposite(new BrokerNativeSignals(F3mDailyFeed.ImportCheckpoint(daily.ExportCheckpoint())),cut,seen),
            "checkpoint-composite-independent-feed-rejected");
        var end=cut.AddMinutes(1);var nextSeen=end.AddMilliseconds(750);
        Check(Step(engine,signals,cut,nextSeen)==Step(fresh.Engine,fresh.Signals,cut,nextSeen),"checkpoint-composite-decisions-equal");
        Check(Json(engine.ExportIsolatedComposite(signals,end,nextSeen))==Json(fresh.Engine.ExportIsolatedComposite(fresh.Signals,end,nextSeen)),
            "checkpoint-composite-exact-suffix");
        var broker=new BrokerState(50,50,0,Array.Empty<Rizan.Virtual.API.Position>(),Array.Empty<Rizan.Virtual.API.HistoricalTrade>(),false,nextSeen,
            Array.Empty<BrokerQuote>(),50,0,null,20);
        var funding=new FundingLifecycle(new FundingBaseline(50,50,Array.Empty<long>(),birth));
        funding.Observe(50,nextSeen,Array.Empty<ExternalCashFlow>());
        var prefix=new F3mBrokerRecoveryAnchor.Prefix(123456,"fixture",1600,new string('b',64),end,nextSeen);
        var anchor=F3mBrokerRecoveryAnchor.Capture(prefix,broker,broker.Closed,Array.Empty<long>(),Array.Empty<long>(),Array.Empty<long>(),funding,50,0);
        Check(F3mBrokerRecoveryAnchor.Validate(Round(anchor),prefix).NetContribution==0,
            "checkpoint-composite-broker-observed-after-logical-close");
        Console.WriteLine("F3M_COMPOSITE_RESULT walletCount=18 dualClock=true signalState=true actualPrimary=false liveQualified=false");
    }
}
