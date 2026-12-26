using Rizan.Portfolio;
using Rizan.Virtual.API;
using System.Text.Json;
using X=Rizan.Portfolio.Xau;
using E=Rizan.Portfolio.Eur;

internal static class F3M109PaperLegFixture
{
    static readonly DateTime T=new(2025,1,6,13,0,0,DateTimeKind.Utc);
    static string Json<TV>(TV v)=>JsonSerializer.Serialize(v);
    static TV Round<TV>(TV v)=>JsonSerializer.Deserialize<TV>(Json(v))!;
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string name){try{a();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED_REJECT_"+name);}
    static (Host Host,Leg Leg) Create(bool xau,double cost)
    {
        var h=new Host{EnableXau=xau,EnableEur=!xau,EnableBtc=false,EnableTrading=true,
            BridgeUrl="wss://example.invalid:25345",BridgeToken="synthetic-only",FeeFactor=cost};
        h.ExpectedAccount=h.Account.Number.ToString();h.Account.Balance=h.Account.Equity=5000;
        h.Server.TimeInUtc=T;
        foreach(var q in new[]{("EURUSD",1.1,1.1001),("XAUUSD",2600d,2600.2),("BTCUSD",50000d,50012d)}){
            var s=h.Symbols.GetSymbol(q.Item1);s.Bid=q.Item2;s.Ask=q.Item3;s.Leverage=q.Item1=="BTCUSD"?50:200;
        }
        h.CreateEngines();
        var l=new Leg(xau?(EngineContext)h.Xau!:h.Eur!,xau,h);l.Set("_lastBridgeAck",T);
        if(xau)l.Set("_snapshot",new X.ExternalSnapshot{ProducedUtc=T,CoverageFromUtc=T.AddDays(-1),
            CoverageToUtc=T.AddDays(1),ForexFactoryOk=true,BlsOk=true,Dfii10=new(){AvailableUtc=T.AddDays(-1),Delta=-.1}});
        return(h,l);
    }
    static void RunCost(bool xau,double cost)
    {
        string id=(xau?"XAU":"EUR")+"-"+cost;
        var full=Create(xau,cost);
        full.Leg.EntryBalance=full.Host.Account.Balance;
        full.Leg.Call("PrepareBasket",xau?(object)new X.Signal(T,1,0,1,2598):new E.Signal(T,1,.001,.001,1.099),T);
        Check(full.Leg.Basket!=null,"paper-leg-basket-prepared-"+id);
        full.Leg.Tracked=full.Leg.Basket;
        full.Leg.Call("ProcessQueue",T);full.Leg.Pump(T,2);
        var wp=F3mPaperWalletCheckpoint.Export(full.Host,id,T);
        var lp=full.Leg.ExportPaperCheckpoint(T);
        Check(wp.Requests==0&&lp.Acks.Length==1&&lp.State.PendingPrepared,"paper-leg-cut-before-ack-"+id);
        var fresh=Create(xau,cost);
        F3mPaperWalletCheckpoint.Import(fresh.Host,Round(wp),id,T);
        fresh.Leg.ImportPaperCheckpoint(Round(lp),T);
        Check(Json(lp)==Json(fresh.Leg.ExportPaperCheckpoint(T))&&ReferenceEquals(fresh.Leg.Tracked,(object)fresh.Leg.Basket),"paper-leg-checkpoint-exact-"+id);
        Reject(()=>Create(xau,cost).Leg.ImportPaperCheckpoint(lp with{Acks=Array.Empty<F3mPaperLegAck>()},T),"paper-leg-missing-ack-rejected-"+id);
        Reject(()=>Create(xau,cost).Leg.ImportPaperCheckpoint(lp with{Symbol="BTCUSD"},T),"paper-leg-wrong-symbol-rejected-"+id);
        var blocked=Create(xau,cost);blocked.Host.BrokerOpen=(_,_,_,_,_,_,_)=>throw new Exception("NEVER_CALL_BROKER");
        Reject(()=>blocked.Leg.ImportPaperCheckpoint(lp,T),"paper-leg-connected-rejected-"+id);
        foreach(var p in new[]{full,fresh}){
            p.Host.Server.TimeInUtc=T.AddSeconds(2);p.Leg.Pump(T.AddSeconds(2),2);
            p.Host.Mark();
        }
        Console.WriteLine($"F3M_PAPER_LEG_ACK {id} fullRequests={full.Host.Requests} restoredRequests={fresh.Host.Requests} fullOpen={full.Host.Positions.Count} restoredOpen={fresh.Host.Positions.Count} fullClosed={full.Host.History.Count} restoredClosed={fresh.Host.History.Count} fullStatus={full.Leg.Type.GetField("_status",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic)!.GetValue(full.Leg.Context)} restoredStatus={fresh.Leg.Type.GetField("_status",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic)!.GetValue(fresh.Leg.Context)}");
        Check(full.Host.Requests<=1&&full.Host.Requests==fresh.Host.Requests&&full.Host.Positions.Count==fresh.Host.Positions.Count&&full.Host.History.Count==fresh.Host.History.Count,"paper-leg-no-duplicate-during-ack-"+id);
        if(cost==1)Check(full.Host.Requests==1&&full.Host.Positions.Count==1,"paper-leg-normal-one-fill-after-ack-"+id);
        else Check(full.Host.Requests==1||((string)full.Leg.State.PendingLabel==""&&full.Host.Positions.Count==0),"paper-leg-stress-resolved-or-blocked-"+id);
        foreach(var p in new[]{full,fresh}){
            p.Host.Server.TimeInUtc=T.AddSeconds(4);p.Leg.Pump(T.AddSeconds(4),2);p.Host.Mark();
        }
        var boundary=T.AddSeconds(4);
        Check(Json(F3mPaperWalletCheckpoint.Export(full.Host,id,boundary))==Json(F3mPaperWalletCheckpoint.Export(fresh.Host,id,boundary)),"paper-leg-wallet-suffix-exact-"+id);
        var a=full.Leg.ExportPaperCheckpoint(boundary);var b=fresh.Leg.ExportPaperCheckpoint(boundary);
        if(Json(a)!=Json(b)){
            using var ja=JsonDocument.Parse(Json(a));using var jb=JsonDocument.Parse(Json(b));
            foreach(var prop in ja.RootElement.EnumerateObject())
                if(prop.Value.GetRawText()!=jb.RootElement.GetProperty(prop.Name).GetRawText())
                    Console.WriteLine("F3M_PAPER_LEG_DIFF "+id+" "+prop.Name);
        }
        Check(Json(a)==Json(b),"paper-leg-native-suffix-exact-"+id);
        if(xau&&cost==1)Check(!a.TrackedAttached&&a.DetachedTrackedJson!=null,"paper-leg-xau-detached-pre-refresh-basket-"+id);
        Console.WriteLine($"F3M_PAPER_LEG_RESULT {id} beforeAckRequests={wp.Requests} afterAckRequests={fresh.Host.Requests} positions={fresh.Host.Positions.Count} exact=true liveQualified=false");
    }
    internal static void Run(){
        foreach(bool xau in new[]{false,true})foreach(double cost in new[]{1d,2d}){
            new NativeArmContext("paper-leg-"+xau+"-"+cost,new Dictionary<string,string?>()).Run(()=>{
                RP.C=new ResearchCase();MacroDirection.Configure("off","");
                EarlyRiskPolicy.Configure(0,4,.5,.25,1000);ReplaySizing.Reset();Cp220Execution.Reset();
                RunCost(xau,cost);
            });
        }
    }
}
