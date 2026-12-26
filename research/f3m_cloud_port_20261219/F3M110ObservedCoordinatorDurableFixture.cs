using System.Text.Json;
using Rizan.CTrader;
using Rizan.F3m;

internal static class F3M110ObservedCoordinatorDurableFixture
{
    static string Json<T>(T c)=>JsonSerializer.Serialize(c);
    static T Round<T>(T c)=>JsonSerializer.Deserialize<T>(Json(c))!;
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string name){try{a();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);}
    static void Minute(BrokerNativeEngine e,DateTime at,bool seed=false,bool stop=false)
    {
        e.AdvanceIsolatedDaily(at);
        e.Open(new(at,at,new(at,2000,2000.26),new(at,1.1,1.1001),new(at,40000,40020)),seed?new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)}:Array.Empty<SeedPoint>());
        e.Tick("EURUSD",at.AddSeconds(58),stop?1.095:1.1003,stop?1.0951:1.1004);
        e.Tick("XAUUSD",at.AddSeconds(59),2001,2001.26);
        e.Tick("BTCUSD",at.AddMilliseconds(59500),40010,40030);
        e.Close(at.AddMinutes(1));e.AdvanceIsolatedDaily(at.AddMinutes(1));
    }
    internal static void Run(){
        var birth=new DateTime(2026,1,5,0,0,0,DateTimeKind.Utc);
        var start=birth.AddYears(-2);
        var xrows=Enumerable.Range(0,733).Select(i=>new Row(start.AddDays(i).AddHours(9),2000,2010,1990,2001,.26,0,true,true)).ToArray();
        var erows=xrows.Select(r=>new Row(r.At,1.1,1.101,1.09,1.1001,.00001,0,false,false)).ToArray();
        var brows=xrows.Select(r=>new Row(r.At,40000,40010,39990,40001,20,0,false,false)).ToArray();
        var xau=new Data{Rows=xrows};var eur=new Data{Rows=erows};var btc=new Data{Rows=brows};
        var at=new DateTime(2024,1,8,9,0,0,DateTimeKind.Utc);
        var seeds=new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)};
        var path=System.IO.Path.GetTempFileName();
        try{
            System.IO.File.WriteAllLines(path,new[]{"timestamp,open,high,low,close,spread,roll,buy_ok,sell_ok"}
                .Concat(xrows.Select(r=>FormattableString.Invariant($"{r.At:yyyy-MM-dd HH:mm:ss}+00:00,{r.Open},{r.High},{r.Low},{r.Close},{r.Spread},0,1,1"))));
            // Production uses includePrimary=true. The synthetic history is the
            // original qualified warm-recovery fixture, not broker market data.
            using var boot=new NativeRecoveryBootstrap(birth,birth.AddYears(2),xau,eur,btc,
                new(new(),new()),new(new(),new()),new(new(),new()),new(),seeds,path,includePrimary:true);
            boot.Replay(xau,eur,btc);
            var calls1=new List<(string,DateTime,DateTime)>();var calls2=new List<(string,DateTime,DateTime)>();
            F3M109ObservedPrimaryFixture.ReceiptBroker? b1=null,b2=null;
            BrokerNativeEngine.IsolatedRuntime Runtime(List<(string,DateTime,DateTime)> calls,Action<F3M109ObservedPrimaryFixture.ReceiptBroker> bind,bool wrong=false)=>new(
                new BrokerContract[]{new(.0001,.0001,.00001,1000,2e6,1000,.005,.00505,200),
                    new(.01,.01,.01,1,2000,1,.005,.00505,200),new(.01,.01,.01,.01,100,.01,wrong ? .01 : .02,.0202,200)},
                200,(wallet,after,due)=>{
                    calls.Add((wallet,after,due));
                    return new[]{new PaperMarketFrame(due,new[]{new BrokerQuote("EURUSD",due,1.1,1.1001),
                        new BrokerQuote("XAUUSD",due,2000,2000.26),new BrokerQuote("BTCUSD",due,40000,40020)})};
                },host=>{var broker=new F3M109ObservedPrimaryFixture.ReceiptBroker(host);bind(broker);return broker.Binding;});
            var full=BrokerNativeEngine.CreateIsolatedWithRuntime(birth,boot.Daily,500,Runtime(calls1,b=>b1=b),boot);
            var minute=birth.AddHours(9);
            Check(full.ActiveShadowWallets==24,"checkpoint-bound-24-native-cohorts");
            Minute(full,minute);Minute(full,minute.AddMinutes(1),true);
            var cap=minute.AddMinutes(2);
            F3mBrokerRecoveryAnchor.Prefix Prefix(DateTime boundary,long sequence)=>new(123456,"coordinator-fixture",sequence,new string('b',64),boundary);
            F3mBrokerRecoveryAnchor.State Anchor(BrokerNativeEngine e,F3M109ObservedPrimaryFixture.ReceiptBroker broker,F3mBrokerRecoveryAnchor.Prefix prefix){
                F3mBrokerRecoveryAnchor.State? a=null;e.Primary.Scope.Run(()=>a=broker.Anchor(prefix));return a!;
            }
            var prefix=Prefix(cap,100);var obs=Anchor(full,b1!,prefix);
            var callsAtCut=b1!.Calls;
            var cut=full.ExportIsolatedCoordinator(cap,obs,prefix);
            Check(cut.Shadows.Length==24&&cut.Primary.Selector!=null&&cut.Primary.Wallet.BrokerObserved&&
                  cut.Shadows.All(w=>!w.Wallet.BrokerObserved&&w.ReceiptWalletId==w.WalletId),"observed-coordinator-native-selector-24-shadows");
            Check(cut.Primary.ReceiptWalletId==null&&b1.Calls==callsAtCut,"observed-coordinator-primary-transport-untouched");
            Console.WriteLine($"F3M_OBSERVED_COORDINATOR_CUT primaryOpen={cut.Primary.Wallet.Open.Length} primaryOpens={b1.Opens} mode={cut.Mode} shadows={cut.Shadows.Length}");
            var payload=F3mCheckpointWire.Encode(cut);
            var durable=F3mCheckpointWire.Decode<BrokerNativeEngine.IsolatedCoordinatorCheckpoint>(payload);
            Check(Json(cut)==Json(durable),"observed-coordinator-durable-exact-state");
            Console.WriteLine($"F3M110_NATIVE_CHECKPOINT_PAYLOAD bytes={payload.Length} shadows={durable.Shadows.Length} primaryOpen={durable.Primary.Wallet.Open.Length}");
            var fresh=BrokerNativeEngine.ImportIsolatedCoordinator(durable,cap,Runtime(calls2,b=>b2=b),Round(obs),prefix);
            Check(b2!.Calls==0&&calls2.Count==0,"observed-coordinator-restore-no-transport");
            Check(Json(cut)==Json(fresh.ExportIsolatedCoordinator(cap,Anchor(fresh,b2,prefix),prefix)),"observed-coordinator-exact-recovered-state");
            Reject(()=>BrokerNativeEngine.ImportIsolatedCoordinator(cut,cap,Runtime(new(),_=>{})),"observed-coordinator-anchor-required");
            Reject(()=>BrokerNativeEngine.ImportIsolatedCoordinator(cut,cap,Runtime(new(),_=>{}),obs,prefix with{Sequence=101}),"observed-coordinator-anchor-mismatch");
            calls1.Clear();Minute(full,cap,false,true);Minute(fresh,cap,false,true);
            var end=cap.AddMinutes(1);var finalPrefix=Prefix(end,102);
            var result=fresh.ExportIsolatedCoordinator(end,Anchor(fresh,b2,finalPrefix),finalPrefix);
            Check(calls1.SequenceEqual(calls2),"observed-coordinator-identical-shadow-receipts");
            Check(Json(result)==Json(full.ExportIsolatedCoordinator(end,Anchor(full,b1,finalPrefix),finalPrefix)),"observed-coordinator-identical-native-suffix");
            Check(b2.Opens==0,"observed-coordinator-no-duplicate-open-on-suffix");
            Console.WriteLine($"F3M_OBSERVED_COORDINATOR_RESULT shadows={result.Shadows.Length} opensAtCut={cut.Primary.Wallet.Open.Length} closesAfterRestore={b2.Closes} primaryOpen={result.Primary.Wallet.Open.Length} exact=true actualBroker=false liveQualified=false");
        }finally{System.IO.File.Delete(path);}
    }
}
