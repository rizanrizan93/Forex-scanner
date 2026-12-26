using Rizan.Portfolio;
using Rizan.CTrader;
using Rizan.Virtual.API;
using System.Text.Json;
internal static class F3M109MarginLatencyFixture
{
    static readonly DateTime At=new(2026,1,5,9,0,0,DateTimeKind.Utc);
    static string Json<T>(T c)=>JsonSerializer.Serialize(c);
    static T Round<T>(T c)=>JsonSerializer.Deserialize<T>(Json(c))!;
    static void Check(bool pass,string name){if(!pass)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string name){try{a();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);}
    readonly record struct ReceiptCall(string Wallet,DateTime After,DateTime Due);
    sealed record Arm(NativeArmContext Scope,Simulation Wallet,List<ReceiptCall> Calls);
    static Arm Create(int cost,string id,bool altered=false)
    {
        var ctx=new NativeArmContext(id+Guid.NewGuid(),new Dictionary<string,string?>{
            ["CP220F4_REFERENCE_ONLY"]="1",["CP220F4_SHADOW_CAPITAL"]="500",
            ["RESEARCH_F3M_NATIVE_SEED"]="broker-fixture",["RESEARCH_BTC_LEVERAGE"]="50"});
        Simulation? w=null;var calls=new List<ReceiptCall>();
        ctx.Run(()=>{
            RP.C=new ResearchCase();Period.StartYear=At.Year;SeedSettings.LastYear=At.Year;
            ReplaySizing.Reset();Cp220Execution.Reset();MacroDirection.Configure("off","");
            EarlyRiskPolicy.Configure(0,4,.5,.25,1000);BtcResearchFilter.Configure(100,.2,30);
            SeedSettings.Current=new SeedConfig(40057,0,0,0,0,0,0,4,0,0,SeedOnly:true,HandoffEquity:5000,
                Modules:new[]{new SeedModule(1010,0,0,0,0)});
            var c=new Scenario("receipt-geometry-fixture",200,cost,0,false,20.75,true,true,false,At.Year,true);
            w=new Simulation(c,new(),new(),new(new(),new()),new(new(),new()),new(),new());
            w.InitializeBrokerShadow(At.AddHours(2));
            foreach(var s in new[]{"EURUSD","XAUUSD","BTCUSD"}){
                var sym=w.BrokerHost.Symbols.GetSymbol(s);
                double ratio=s=="BTCUSD"?(altered ? .01 : .02):.005;
                sym.BindCheckpointMargin(ratio,ratio*1.01);
            }
            w.InstallObservedLatency(id,(wallet,after,due)=>{
                calls.Add(new(wallet,after,due));
                return new[]{new PaperMarketFrame(due,new[]{
                    new BrokerQuote("EURUSD",due,1.1,1.1001),
                    new BrokerQuote("XAUUSD",due,2600,2600.2),
                    new BrokerQuote("BTCUSD",due,50000,50012)})};
            });
        });
        return new(ctx,w!,calls);
    }
    static Simulation.PaperSimulationCheckpoint Export(Arm a,string id,DateTime cap)
    {
        Simulation.PaperSimulationCheckpoint? p=null;a.Scope.Run(()=>p=a.Wallet.ExportPaperSimulation(id,cap));return p!;
    }
    static void Minute(Arm a,DateTime at,bool seed,bool stop)
    {
        a.Scope.Run(()=>{
            a.Wallet.OpenBrokerMinute(new(at,at,new(at,2600,2600.2),new(at,1.1,1.1001),new(at,50000,50012)),
                seed?new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)}:Array.Empty<SeedPoint>());
            a.Wallet.AdvanceBrokerQuote("EURUSD",new(at.AddSeconds(58),stop?1.095:1.1002,stop?1.0951:1.1003),at.AddSeconds(58));
            a.Wallet.AdvanceBrokerQuote("XAUUSD",new(at.AddSeconds(59),2600,2600.2),at.AddSeconds(59));
            a.Wallet.CloseBrokerMinute(at.AddMinutes(1));
        });
    }
    static void Test(int cost)
    {
        var id="receipt-geometry-"+cost;
        var full=Create(cost,id);
        Minute(full,At,false,false);
        var cap=At.AddMinutes(1);var cut=Export(full,id,cap);
        Check(cut.ReceiptWalletId==id&&cut.Wallet.Contracts.Single(x=>x.Symbol=="BTCUSD").LongRatio==.02,
            "checkpoint-bound-receipt-margin-identity-"+cost);
        var fresh=Create(cost,id);
        fresh.Scope.Run(()=>fresh.Wallet.ImportPaperSimulation(Round(cut),id,cap));
        Check(fresh.Calls.Count==0&&Json(cut)==Json(Export(fresh,id,cap)),"checkpoint-no-receipt-replayed-on-import-"+cost);
        var wrong=Create(cost,id,true);
        wrong.Scope.Run(()=>Reject(()=>wrong.Wallet.ImportPaperSimulation(cut,id,cap),"checkpoint-altered-margin-ratio-rejected-"+cost));
        var wrongId=Create(cost,id+"-other");
        wrongId.Scope.Run(()=>Reject(()=>wrongId.Wallet.ImportPaperSimulation(cut,id,cap),"checkpoint-altered-receipt-identity-rejected-"+cost));
        Minute(full,cap,true,false);Minute(fresh,cap,true,false);
        var next=cap.AddMinutes(1);var active=Export(fresh,id,next);
        Console.WriteLine($"F3M_MARGIN_LATENCY_BOUNDARY cost={cost} calls={fresh.Calls.Count} requests={active.Wallet.Requests} open={active.Wallet.Open.Length} closed={active.Wallet.Closed.Length} margin={active.Wallet.Margin:R} postfill={active.Seed.PostfillCloses}");
        Check(fresh.Calls.Count==1&&full.Calls.SequenceEqual(fresh.Calls)&&active.Wallet.Open.Length==1&&active.Wallet.Margin>0,
            "checkpoint-native-delayed-receipt-and-margin-"+cost);
        Check(Math.Abs(active.Wallet.Margin-active.Wallet.Open.Sum(p=>p.Units*active.Wallet.Contracts.Single(s=>s.Symbol==p.Symbol).Ask*.005))<1e-8,
            "checkpoint-linear-margin-arithmetic-"+cost);
        Check(Json(active)==Json(Export(full,id,next)),"checkpoint-delayed-native-suffix-exact-"+cost);
        var resumed=Create(cost,id);
        resumed.Scope.Run(()=>resumed.Wallet.ImportPaperSimulation(Round(active),id,next));
        Minute(full,next,false,true);Minute(resumed,next,false,true);
        var end=next.AddMinutes(1);var final=Export(resumed,id,end);
        Check(resumed.Calls.Count==0&&final.Wallet.Open.Length==0&&final.Wallet.Closed.Length==1&&Json(final)==Json(Export(full,id,end)),
            "checkpoint-delayed-position-settled-once-"+cost);
        resumed.Scope.Run(()=>{
            resumed.Wallet.BrokerHost.Symbols.GetSymbol("BTCUSD").BrokerMargin=(_,_)=>0;
            Reject(()=>resumed.Wallet.ExportPaperSimulation(id,end),"checkpoint-unknown-margin-callback-rejected-"+cost);
        });
        fresh.Scope.Run(()=>{
            fresh.Wallet.BrokerHost.BeforeMarketFill=()=>{};
            Reject(()=>fresh.Wallet.ExportPaperSimulation(id,next),"checkpoint-unknown-receipt-callback-rejected-"+cost);
        });
        Console.WriteLine($"F3M_MARGIN_LATENCY_RESULT cost={cost} calls={full.Calls.Count} marginAtCut={active.Wallet.Margin:R} closed={final.Wallet.Closed.Length} exact=true liveQualified=false");
    }
    internal static void Run(){Test(1);Test(2);}
}
