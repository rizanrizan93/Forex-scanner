using Rizan.Portfolio;
using System.Text.Json;
internal static class F3M109SizingCheckpointFixture
{
    static string Json<T>(T value)=>JsonSerializer.Serialize(value);
    static T Round<T>(T value)=>JsonSerializer.Deserialize<T>(Json(value))!;
    static void Check(bool condition,string label){if(!condition)throw new Exception(label);Console.WriteLine("PASS "+label);}
    static void Reject(Action a,string label){try{a();}catch(InvalidDataException){Check(true,label);return;}throw new Exception("EXPECTED_REJECT_"+label);}
    static readonly DateTime T=new(2025,1,6,0,0,0,DateTimeKind.Utc);
    static NativeArmContext New(string id,string cash="50")=>new(id,new Dictionary<string,string?>{
        ["F3M_BROKER_PRIMARY_BALANCE"]=cash,["ADAPTIVE_GUARD"]="1",["XAU_START_UTC"]="12"});
    static void Configure(){ReplaySizing.Reset();EarlyRiskPolicy.Configure(7,4,.5,.25,1000);}
    static void Prior()
    {
        ReplaySizing.ExternalContribution(50);
        for(int i=0;i<4;i++){
            var at=T.AddMinutes(i);double pnl=i==0?1:-3;
            ReplaySizing.Settle(pnl);EarlyRiskPolicy.Record("XAUUSD",at,pnl);
        }
        ReplaySizing.Cap(10,ReplaySizing.Factor("XAUUSD",T.AddMinutes(4)),12);
    }
    static string Continue()
    {
        var a=ReplaySizing.Cap(10,ReplaySizing.Factor("XAUUSD",T.AddMinutes(6)),9);
        var b=EarlyRiskPolicy.Factor("XAUUSD",T.AddMinutes(6),92);
        ReplaySizing.Settle(5);EarlyRiskPolicy.Record("XAUUSD",T.AddMinutes(7),5);
        ReplaySizing.ExternalContribution(17);
        return Json(new{a,b,sizing=ReplaySizing.ExportCheckpoint(),early=EarlyRiskPolicy.ExportCheckpoint()});
    }
    internal static void Run()
    {
        var left=New("original");var right=New("recovered");
        ReplaySizing.Checkpoint? s=null;EarlyRiskPolicy.Checkpoint? e=null;string? result=null;
        DateTime cut=T.AddMinutes(5);
        left.Run(()=>{Configure();Prior();s=Round(ReplaySizing.ExportCheckpoint());e=Round(EarlyRiskPolicy.ExportCheckpoint());
            Check(s.Balance==92&&s.Peak==101&&s.Settlements==4,"sizing-deposit-and-settlements-preserved");
            Check(EarlyRiskPolicy.Factor("XAUUSD",cut,92)==.25,"sizing-early-risk-actual-history-veto");
            result=Continue();});
        right.Run(()=>{Configure();ReplaySizing.ImportCheckpoint(s!,cut);EarlyRiskPolicy.ImportCheckpoint(e!,cut);
            Check(Json(s)==Json(ReplaySizing.ExportCheckpoint())&&Json(e)==Json(EarlyRiskPolicy.ExportCheckpoint()),"sizing-exact-restore");
            Check(result==Continue(),"sizing-exact-suffix");
            Reject(()=>ReplaySizing.ImportCheckpoint(s!,T.AddMinutes(3)),"sizing-future-clock-rejected");
            Reject(()=>EarlyRiskPolicy.ImportCheckpoint(e!,T.AddMinutes(1)),"early-history-future-rejected");
        });
        New("wrong","100").Run(()=>{Configure();Reject(()=>ReplaySizing.ImportCheckpoint(s!,cut),"sizing-initial-wallet-identity-rejected");});
        New("other").Run(()=>{Configure();Check(ReplaySizing.ExportCheckpoint().Balance==50&&EarlyRiskPolicy.ExportCheckpoint().History.Length==0,"sizing-isolated-other-scope");});
    }
}
