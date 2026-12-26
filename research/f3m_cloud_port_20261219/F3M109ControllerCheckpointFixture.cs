using Rizan.Portfolio;
using Rizan.Virtual.API;
using System.Text.Json;

internal static class F3M109ControllerCheckpointFixture
{
    static readonly DateTime T=new(2025,1,6,13,0,0,DateTimeKind.Utc);
    static string Json<TV>(TV v)=>JsonSerializer.Serialize(v);
    static TV Round<TV>(TV v)=>JsonSerializer.Deserialize<TV>(Json(v))!;
    static void Check(bool ok,string label){if(!ok)throw new Exception(label);Console.WriteLine("PASS "+label);}
    static void Reject(Action a,string label){try{a();}catch(InvalidDataException){Check(true,label);return;}throw new Exception("EXPECTED_REJECT_"+label);}
    static Host Create(bool btc,double cost,double cash)
    {
        var host=new Host{EnableBtc=btc,EnableXau=false,EnableEur=!btc,EnableTrading=true,
            BridgeUrl="wss://example.invalid:25345",BridgeToken="synthetic-only",FeeFactor=cost};
        host.ExpectedAccount=host.Account.Number.ToString();host.Account.Balance=host.Account.Equity=cash;
        host.Server.TimeInUtc=T;
        foreach(var q in new[]{("EURUSD",1.1,1.1001),("XAUUSD",2600d,2600.2),("BTCUSD",50000d,50012d)}){
            var s=host.Symbols.GetSymbol(q.Item1);s.Bid=q.Item2;s.Ask=q.Item3;s.Leverage=q.Item1=="BTCUSD"?50:200;
        }
        host.CreateEngines();
        if(btc)host.Btc!.ReplayStart();
        else {var l=new Leg(host.Eur!,false,host);l.Set("_lastBridgeAck",T);}
        return host;
    }
    static void Setup(){
        RP.C=new ResearchCase{BtcBatchOrders=4,BtcBatchSeconds=180,BtcBatchRisk=.025,BtcBatchMargin=.1,BtcBatchZone=.5,BtcBuyHours=1};
        MacroDirection.Configure("off","");EarlyRiskPolicy.Configure(0,4,.5,.25,1000);Cp220Execution.Reset();
        Period.StartYear=T.Year;SeedSettings.LastYear=T.Year;
    }
    static void Btc(double cost)
    {
        var id="BTC-"+cost;
        var full=Create(true,cost,2_000_000);
        full.Btc!.Enter(new(T,1,100,50012),T);full.Mark();
        Check(full.Positions.Count==1&&full.Btc.ResearchBatchQueued&&full.Requests==1,"checkpoint-btc-active-batch-"+id);
        var wallet=F3mPaperWalletCheckpoint.Export(full,id,T);var native=full.Btc.ExportPaperCheckpoint(T);
        var fresh=Create(true,cost,2_000_000);
        F3mPaperWalletCheckpoint.Import(fresh,Round(wallet),id,T);fresh.Btc!.ImportPaperCheckpoint(Round(native),T);
        Check(Json(native)==Json(fresh.Btc.ExportPaperCheckpoint(T))&&fresh.Btc.ResearchBatchQueued,"checkpoint-btc-restore-exact-"+id);
        var bad=Create(true,cost,2_000_000);F3mPaperWalletCheckpoint.Import(bad,Round(wallet),id,T);
        Reject(()=>bad.Btc!.ImportPaperCheckpoint(native with{Profile="wrong"},T),"checkpoint-btc-profile-rejected-"+id);
        var connected=Create(true,cost,2_000_000);connected.BrokerOpen=(_,_,_,_,_,_,_)=>throw new Exception("NEVER_CALL");
        Reject(()=>connected.Btc!.ImportPaperCheckpoint(native,T),"checkpoint-btc-connected-rejected-"+id);
        foreach(var h in new[]{full,fresh}){
            for(int i=1;i<=8;i++){h.Server.TimeInUtc=T.AddSeconds(i);h.Btc!.Manage(h.Server.TimeInUtc);h.Mark();}
        }
        var b=T.AddSeconds(8);
        Check(full.Requests>1&&full.Requests==fresh.Requests&&full.Positions.Select(p=>p.Label).Distinct().Count()==full.Positions.Count,"checkpoint-btc-batch-suffix-no-duplicate-"+id);
        Check(Json(F3mPaperWalletCheckpoint.Export(full,id,b))==Json(F3mPaperWalletCheckpoint.Export(fresh,id,b))&&Json(full.Btc.ExportPaperCheckpoint(b))==Json(fresh.Btc.ExportPaperCheckpoint(b)),"checkpoint-btc-batch-suffix-exact-"+id);
        int requests=full.Requests,open=full.Positions.Count;
        foreach(var h in new[]{full,fresh}){h.Server.TimeInUtc=T.AddHours(1).AddSeconds(1);h.Btc!.Manage(h.Server.TimeInUtc);h.Mark();}
        b=full.Server.TimeInUtc;
        Check(full.Positions.Count==0&&full.History.Count>0&&Json(F3mPaperWalletCheckpoint.Export(full,id,b))==Json(F3mPaperWalletCheckpoint.Export(fresh,id,b))&&Json(full.Btc.ExportPaperCheckpoint(b))==Json(fresh.Btc.ExportPaperCheckpoint(b)),"checkpoint-btc-expiry-exact-"+id);
        Console.WriteLine($"F3M_PAPER_BTC_RESULT cost={cost} cutRequests=1 suffixRequests={requests} openAfterSuffix={open} closed={fresh.History.Count} exact=true liveQualified=false");
    }
    static void Seed(double cost)
    {
        var id="SEED-"+cost;SeedSettings.Current=BrokerProfiles.Read("MediumProfile").Seed;
        var full=Create(false,cost,500);var daily=new F3mDailyFeed(T.Date);daily.Advance(T);
        var aRecords=new List<long>();var s=new SeedController(full,cost,h=>aRecords.Add(h.PositionId),brokerDaily:daily);
        var mod=SeedSettings.Current!.Modules!.First();
        var p=new SeedPoint(T,0,1,(mod.Id<<8)|1,.001,1.099);
        s.SelectCaae(T,true);Check(s.ReceiveNativeSeeds(T,new[]{p}),"checkpoint-seed-admitted-"+id);s.Enter(T);full.Mark();
        Check(full.Requests==1&&full.Positions.Count==1&&s.Active,"checkpoint-seed-protected-position-"+id);
        var wp=F3mPaperWalletCheckpoint.Export(full,id,T);var sp=s.ExportPaperCheckpoint(T);
        var fresh=Create(false,cost,500);var d2=new F3mDailyFeed(T.Date);d2.Advance(T);
        var bRecords=new List<long>();var r=new SeedController(fresh,cost,h=>bRecords.Add(h.PositionId),brokerDaily:d2);
        F3mPaperWalletCheckpoint.Import(fresh,Round(wp),id,T);r.ImportPaperCheckpoint(Round(sp),T);
        Check(bRecords.Count==0&&Json(sp)==Json(r.ExportPaperCheckpoint(T)),"checkpoint-seed-no-duplicate-callback-"+id);
        var pairs=new[]{(H:full,S:s,D:daily),(H:fresh,S:r,D:d2)};
        foreach(var z in pairs){
            z.H.Server.TimeInUtc=T.AddMinutes(10);z.D.Advance(z.H.Server.TimeInUtc);
            var sym=z.H.Symbols.GetSymbol("EURUSD");sym.Bid=1.1005;sym.Ask=1.1006;z.H.Mark();
            if(!z.H.ClosePosition(z.H.Positions.Single()).IsSuccessful)throw new Exception("SEED_TEST_CLOSE");
            z.S.Manage(z.H.Server.TimeInUtc);z.S.Manage(z.H.Server.TimeInUtc);
        }
        var b=full.Server.TimeInUtc;
        Check(aRecords.SequenceEqual(bRecords)&&aRecords.Count==1,"checkpoint-seed-receipt-once-"+id);
        Check(Json(F3mPaperWalletCheckpoint.Export(full,id,b))==Json(F3mPaperWalletCheckpoint.Export(fresh,id,b))&&Json(s.ExportPaperCheckpoint(b))==Json(r.ExportPaperCheckpoint(b)),"checkpoint-seed-suffix-exact-"+id);
        Console.WriteLine($"F3M_PAPER_SEED_RESULT cost={cost} requests={fresh.Requests} settlements={bRecords.Count} exact=true liveQualified=false");
    }
    internal static void Run(){
        foreach(double cost in new[]{1d,2d}){
            new NativeArmContext("btc-"+cost,new Dictionary<string,string?>()).Run(()=>{Setup();Btc(cost);});
            new NativeArmContext("seed-"+cost,new Dictionary<string,string?>{{"RESEARCH_F3M_NATIVE_SEED","broker"},{"F3M_NATIVE_WALLET_BIRTH",T.Date.ToString("O")}}).Run(()=>{Setup();Seed(cost);});
        }
    }
}
