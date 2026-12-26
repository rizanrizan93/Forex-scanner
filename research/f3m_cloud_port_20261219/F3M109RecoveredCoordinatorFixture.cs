using System.Text.Json;

internal static class F3M109RecoveredCoordinatorFixture
{
    static string Json<T>(T c)=>JsonSerializer.Serialize(c);
    static T Round<T>(T c)=>JsonSerializer.Deserialize<T>(Json(c))!;
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string name){try{a();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);}
    static void Minute(BrokerNativeEngine e,DateTime at)
    {
        e.AdvanceIsolatedDaily(at);
        e.Open(new(at,at,new(at,2000,2000.26),new(at,1.1,1.1001),new(at,40000,40020)),Array.Empty<SeedPoint>());
        e.Tick("EURUSD",at.AddSeconds(58),1.1003,1.1004);
        e.Tick("XAUUSD",at.AddSeconds(59),2001,2001.26);
        e.Tick("BTCUSD",at.AddMilliseconds(59500),40010,40030);
        e.Close(at.AddMinutes(1));e.AdvanceIsolatedDaily(at.AddMinutes(1));
    }
    internal static void Run(){
        var birth=new DateTime(2026,1,1,0,0,0,DateTimeKind.Utc);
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
            var full=new BrokerNativeEngine(birth,boot.Daily,50,_=>{},recovery:boot);
            Check(full.ActiveShadowWallets==24,"checkpoint-recovered-24-real-native-cohorts");
            Minute(full,birth);
            Minute(full,birth.AddMinutes(1));
            var cap=birth.AddMinutes(2);
            var cut=full.ExportIsolatedCoordinator(cap);
            Check(cut.Addresses.Count(x=>x.Recovered)==24&&cut.PendingCohorts.Length==18,"checkpoint-recovered-promoted-and-anniversary-identities");
            var older=cut.Addresses.Zip(cut.Shadows).Where(z=>z.First.Address.Role=="older"&&z.First.Address.Mode=="I").ToArray();
            Check(older.Length==2&&older.All(z=>z.Second.Wallet.Closed.Length>0&&z.Second.Wallet.Balance!=100)
                &&older.Select(z=>z.Second.Wallet.Balance).Distinct().Count()==2,"checkpoint-recovered-historical-cash-and-receipts");
            var fresh=BrokerNativeEngine.ImportIsolatedCoordinator(Round(cut),cap);
            Check(Json(cut)==Json(fresh.ExportIsolatedCoordinator(cap)),"checkpoint-recovered-24-exact-roundtrip");
            Reject(()=>BrokerNativeEngine.ImportIsolatedCoordinator(cut with{PendingCohorts=Array.Empty<RecoveryCohortPlan.Address>()},cap),"checkpoint-recovered-pending-cohort-omission");
            Reject(()=>BrokerNativeEngine.ImportIsolatedCoordinator(cut with{Addresses=cut.Addresses.Select((x,i)=>i==0?x with{Recovered=false}:x).ToArray()},cap),"checkpoint-recovered-promotion-identity");
            foreach(var e in new[]{full,fresh}){
                Minute(e,cap);
                Minute(e,birth.AddDays(1));
                Minute(e,birth.AddDays(1).AddMinutes(1));
            }
            var end=birth.AddDays(1).AddMinutes(2);
            var restored=fresh.ExportIsolatedCoordinator(end);
            Check(Json(restored)==Json(full.ExportIsolatedCoordinator(end)),"checkpoint-recovered-24-exact-suffix");
            var anniversary=birth.AddYears(1);
            foreach(var e in new[]{full,fresh}){
                Minute(e,anniversary);
                Minute(e,anniversary.AddMinutes(1));
            }
            var last=fresh.ExportIsolatedCoordinator(anniversary.AddMinutes(2));
            Check(last.Shadows.Length==42&&last.PendingCohorts.Length==0,"checkpoint-recovered-anniversary-born-once");
            Check(Json(last)==Json(full.ExportIsolatedCoordinator(anniversary.AddMinutes(2))),"checkpoint-recovered-42-exact-suffix");
            Console.WriteLine($"F3M_RECOVERED_COORDINATOR_RESULT restored=24 final={last.Shadows.Length} olderReceipts={older.Sum(z=>z.Second.Wallet.Closed.Length)} initial=50 exact=true virtualOnly=true liveQualified=false");
        }finally{System.IO.File.Delete(path);}
    }
}
