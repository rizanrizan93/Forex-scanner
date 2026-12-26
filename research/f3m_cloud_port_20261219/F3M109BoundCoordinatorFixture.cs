using System.Text.Json;
using Rizan.CTrader;

internal static class F3M109BoundCoordinatorFixture
{
    static string Json<T>(T c)=>JsonSerializer.Serialize(c);
    static T Round<T>(T c)=>JsonSerializer.Deserialize<T>(Json(c))!;
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string name){try{a();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);}
    static void Minute(BrokerNativeEngine e,DateTime at,bool seed=false)
    {
        e.AdvanceIsolatedDaily(at);
        e.Open(new(at,at,new(at,2000,2000.26),new(at,1.1,1.1001),new(at,40000,40020)),seed?new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)}:Array.Empty<SeedPoint>());
        e.Tick("EURUSD",at.AddSeconds(58),1.1003,1.1004);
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
            BrokerNativeEngine.IsolatedRuntime Runtime(List<(string,DateTime,DateTime)> calls,bool wrong=false)=>new(
                new BrokerContract[]{new(.0001,.0001,.00001,1000,2e6,1000,.005,.00505,200),
                    new(.01,.01,.01,1,2000,1,.005,.00505,200),new(.01,.01,.01,.01,100,.01,wrong ? .01 : .02,.0202,200)},
                200,(wallet,after,due)=>{
                    calls.Add((wallet,after,due));
                    return new[]{new PaperMarketFrame(due,new[]{new BrokerQuote("EURUSD",due,1.1,1.1001),
                        new BrokerQuote("XAUUSD",due,2000,2000.26),new BrokerQuote("BTCUSD",due,40000,40020)})};
                });
            var full=BrokerNativeEngine.CreateIsolatedWithRuntime(birth,boot.Daily,50,Runtime(calls1),boot);
            var minute=birth.AddHours(9);
            Check(full.ActiveShadowWallets==24,"checkpoint-bound-24-native-cohorts");
            Minute(full,minute);
            var cap=minute.AddMinutes(1);var cut=full.ExportIsolatedCoordinator(cap);
            Check(cut.Shadows.Append(cut.Primary).All(w=>w.ReceiptWalletId==w.WalletId &&
                w.Wallet.Contracts.Single(x=>x.Symbol=="BTCUSD").LongRatio==.02),"checkpoint-bound-all-wallet-geometries");
            var fresh=BrokerNativeEngine.ImportIsolatedCoordinator(Round(cut),cap,Runtime(calls2));
            Check(calls2.Count==0&&Json(cut)==Json(fresh.ExportIsolatedCoordinator(cap)),"checkpoint-bound-no-receipt-replayed");
            Reject(()=>BrokerNativeEngine.ImportIsolatedCoordinator(cut,cap),"checkpoint-bound-runtime-required");
            Reject(()=>BrokerNativeEngine.ImportIsolatedCoordinator(cut,cap,Runtime(new(),true)),"checkpoint-bound-wrong-geometry-rejected");
            calls1.Clear();
            Minute(full,cap,true);Minute(fresh,cap,true);
            var end=cap.AddMinutes(1);var result=fresh.ExportIsolatedCoordinator(end);
            Console.WriteLine($"F3M_BOUND_COORDINATOR_BOUNDARY calls={calls2.Count} open={result.Shadows.Sum(w=>w.Wallet.Open.Length)} primaryOpen={result.Primary.Wallet.Open.Length}");
            Check(calls1.SequenceEqual(calls2),"checkpoint-bound-identical-receipt-sequence");
            Check(Json(result)==Json(full.ExportIsolatedCoordinator(end)),"checkpoint-bound-equal-native-suffix");
            Check(calls2.Count>0,"checkpoint-bound-actual-synthetic-native-receipt");
            var anniversary=birth.AddYears(1);
            foreach(var e in new[]{full,fresh}){Minute(e,anniversary);Minute(e,anniversary.AddMinutes(1));}
            var last=fresh.ExportIsolatedCoordinator(anniversary.AddMinutes(2));
            Check(last.Shadows.Length==42&&last.Shadows.All(w=>w.ReceiptWalletId==w.WalletId),"checkpoint-bound-anniversary-receipt-identity");
            Check(Json(last)==Json(full.ExportIsolatedCoordinator(anniversary.AddMinutes(2))),"checkpoint-bound-anniversary-equal");
            Console.WriteLine($"F3M_BOUND_COORDINATOR_RESULT wallets={last.Shadows.Length} calls={calls2.Count} exact=true virtualOnly=true liveQualified=false");
        }finally{System.IO.File.Delete(path);}
    }
}
