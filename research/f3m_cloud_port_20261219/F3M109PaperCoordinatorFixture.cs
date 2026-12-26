using System.Text.Json;
internal static class F3M109PaperCoordinatorFixture
{
    static readonly DateTime At=new(2026,1,5,9,0,0,DateTimeKind.Utc);
    static string Json<T>(T c)=>JsonSerializer.Serialize(c);
    static T Round<T>(T c)=>JsonSerializer.Deserialize<T>(Json(c))!;
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string name){try{a();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);}
    static void Minute(BrokerNativeEngine e,DateTime at,bool seed)
    {
        e.AdvanceIsolatedDaily(at);
        var eur=new F3mBrokerWalletQuote(at,1.1,1.1001);
        var xau=new F3mBrokerWalletQuote(at,2600,2600.2);
        var btc=new F3mBrokerWalletQuote(at,50000,50012);
        e.Open(new(at,at,xau,eur,btc),seed?new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)}:Array.Empty<SeedPoint>());
        e.Tick("EURUSD",at.AddSeconds(2),1.095,1.0951);
        e.Tick("XAUUSD",at.AddSeconds(3),2600.1,2600.3);
        e.Tick("BTCUSD",at.AddSeconds(4),49990,50002);
        // Keep both EUR and XAU bridge acknowledgements within the existing 25s guard.
        e.Tick("EURUSD",at.AddSeconds(58),1.095,1.0951);
        e.Tick("XAUUSD",at.AddSeconds(59),2600.1,2600.3);
        e.Close(at.AddMinutes(1));
        e.AdvanceIsolatedDaily(at.AddMinutes(1));
    }
    internal static void Run()
    {
        var full=new BrokerNativeEngine(At.Date,new F3mDailyFeed(At.Date),50,_=>{});
        Minute(full,At,true);
        var cap=At.AddMinutes(1);
        var cut=full.ExportIsolatedCoordinator(cap);
        Check(cut.Shadows.Length==18&&cut.Primary.Wallet.Balance<=50&&cut.Primary.Selector!=null,
            "checkpoint-coordinator-grid");
        Check(cut.Evidence.Pending.Length>0,"checkpoint-coordinator-pending-evidence");
        var fresh=BrokerNativeEngine.ImportIsolatedCoordinator(Round(cut),cap);
        Check(Json(cut)==Json(fresh.ExportIsolatedCoordinator(cap)),"checkpoint-coordinator-roundtrip");
        Reject(()=>BrokerNativeEngine.ImportIsolatedCoordinator(cut with{Shadows=cut.Shadows.Skip(1).ToArray()},cap),
            "checkpoint-coordinator-missing-arm");
        Reject(()=>BrokerNativeEngine.ImportIsolatedCoordinator(cut,cap.AddMinutes(1)),"checkpoint-coordinator-wrong-boundary");
        foreach(var e in new[]{full,fresh}){
            Minute(e,cap,false);
            Minute(e,At.AddDays(1),false);
            Minute(e,At.AddDays(1).AddMinutes(1),false);
        }
        var end=At.AddDays(1).AddMinutes(2);var after=fresh.ExportIsolatedCoordinator(end);
        Check(Json(after)==Json(full.ExportIsolatedCoordinator(end)),"checkpoint-coordinator-suffix-exact");
        Console.WriteLine($"F3M_COORDINATOR_DECISIONS cut={cut.Primary.Selector!.Evaluations} after={after.Primary.Selector!.Evaluations} certified={after.Evidence.Certified:O}");
        Check(after.Evidence.Certified==At.AddDays(1).AddMinutes(1)&&after.Primary.Selector!.Evaluations>=2,
            "checkpoint-coordinator-new-selector-decision");
        Console.WriteLine($"F3M_PAPER_COORDINATOR_RESULT shadows={after.Shadows.Length} selector={after.Mode} evaluations={after.Primary.Selector.Evaluations} initial=50 virtualOnly=true exact=true liveQualified=false");
    }
}
