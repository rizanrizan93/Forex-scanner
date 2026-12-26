using System.Text.Json;
using Rizan.Portfolio;

internal static class F3M109PaperSimulationFixture
{
    static readonly DateTime At=new(2026,1,5,9,0,0,DateTimeKind.Utc);
    static string Json<T>(T x)=>JsonSerializer.Serialize(x);
    static T Round<T>(T x)=>JsonSerializer.Deserialize<T>(Json(x))!;
    static void Check(bool pass,string name){if(!pass)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action action,string name){try{action();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED_REJECTION "+name);}
    sealed record Arm(NativeArmContext Scope,Simulation Wallet);
    static Arm Create(int cost,string scope)
    {
        var context=new NativeArmContext(scope,new Dictionary<string,string?>{
            ["CP220F4_REFERENCE_ONLY"]="1",["CP220F4_SHADOW_CAPITAL"]="500",
            ["RESEARCH_F3M_NATIVE_SEED"]="broker-fixture",["RESEARCH_BTC_LEVERAGE"]="50"});
        Simulation? result=null;
        context.Run(()=>{
            RP.C=new ResearchCase();
            Period.StartYear=At.Year;SeedSettings.LastYear=At.Year;
            ReplaySizing.Reset();Cp220Execution.Reset();MacroDirection.Configure("off","");
            EarlyRiskPolicy.Configure(0,4,.5,.25,1000);BtcResearchFilter.Configure(100,.2,30);
            SeedSettings.Current=new SeedConfig(40057,0,0,0,0,0,0,4,0,0,
                SeedOnly:true,HandoffEquity:5000,Modules:new[]{new SeedModule(1010,0,0,0,0)});
            var c=new Scenario("paper-sim-fixture",200,cost,0,false,20.75,true,true,false,At.Year,true);
            result=new Simulation(c,new(),new(),new(new(),new()),new(new(),new()),new(),new());
            result.InitializeBrokerShadow(At.AddHours(2));
        });
        return new(context,result!);
    }
    static void Open(Arm a,DateTime at,bool seed)
    {
        var q=new F3mBrokerWalletQuote(at,1.1,1.1001);
        a.Wallet.OpenBrokerMinute(new(at,at,null,q,null),seed?new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)}:null);
    }
    static Simulation.PaperSimulationCheckpoint Export(Arm a,string id,DateTime cap)
    {
        Simulation.PaperSimulationCheckpoint? p=null;
        a.Scope.Run(()=>p=a.Wallet.ExportPaperSimulation(id,cap));
        return p!;
    }
    static void RunCost(int cost)
    {
        var id="paper-sim-"+cost;
        var full=Create(cost,id+"-full");
        var boundary=At.AddMinutes(1);
        full.Scope.Run(()=>{
            Open(full,At,true);
            Check(full.Wallet.BrokerWalletSnapshot().Positions==1,"checkpoint-sim-active-"+cost);
            Reject(()=>full.Wallet.ExportPaperSimulation(id,boundary),"checkpoint-sim-open-minute-rejected-"+cost);
            var tick=At.AddSeconds(2);
            full.Wallet.AdvanceBrokerQuote("EURUSD",new(tick,1.1002,1.1003),tick);
            full.Wallet.CloseBrokerMinute(boundary);
        });
        var cut=Export(full,id,boundary);
        Check(cut.Wallet.Open.Length==1,"checkpoint-sim-cut-open-"+cost);
        var fresh=Create(cost,id+"-fresh");
        fresh.Scope.Run(()=>fresh.Wallet.ImportPaperSimulation(Round(cut),id,boundary));
        Check(Json(cut)==Json(Export(fresh,id,boundary)),"checkpoint-sim-roundtrip-"+cost);
        var bad=Create(cost,id+"-bad");
        bad.Scope.Run(()=>Reject(()=>bad.Wallet.ImportPaperSimulation(cut,id,boundary.AddMinutes(1)),"checkpoint-sim-wrong-boundary-"+cost));
        foreach(var a in new[]{full,fresh})a.Scope.Run(()=>{
            Open(a,boundary,false);
            var at=boundary.AddSeconds(2);
            a.Wallet.AdvanceBrokerQuote("EURUSD",new(at,1.095,1.0951),at);
            a.Wallet.CloseBrokerMinute(boundary.AddMinutes(1));
        });
        var cap=boundary.AddMinutes(1);
        var final=Export(fresh,id,cap);
        Check(final.Wallet.Open.Length==0&&final.Wallet.Closed.Length==1&&final.Wallet.Requests==1,"checkpoint-sim-receipt-once-"+cost);
        Check(Json(final)==Json(Export(full,id,cap)),"checkpoint-sim-suffix-exact-"+cost);
        Console.WriteLine($"F3M_PAPER_SIM_RESULT cost={cost} requests={final.Wallet.Requests} closed={final.Wallet.Closed.Length} exact=true liveQualified=false");
    }
    internal static void Run(){RunCost(1);RunCost(2);}
}
