using Rizan.Portfolio;
using System.Text.Json;
using System.Text.Json.Serialization;

internal static class F3M109GrowthCheckpointFixture
{
    static readonly JsonSerializerOptions Options=new(){NumberHandling=JsonNumberHandling.AllowNamedFloatingPointLiterals};
    static string Json<T>(T value)=>JsonSerializer.Serialize(value,Options);
    static T Round<T>(T value)=>JsonSerializer.Deserialize<T>(Json(value),Options)!;
    static void Check(bool condition,string label){if(!condition)throw new Exception(label);Console.WriteLine("PASS "+label);}
    static void Reject(Action a,string label){try{a();}catch(InvalidDataException){Check(true,label);return;}throw new Exception("EXPECTED_REJECTION_"+label);}
    static string Decisions((SeedPoint[] Seeds,SignalPoint? Eur,SignalPoint? Xau,BtcSignal? Btc,int Confirmation) r)
        =>Json(new {r.Seeds,r.Eur,r.Xau,r.Btc,r.Confirmation});
    static void RouterFixture()
    {
        var t=new DateTime(2025,1,6,10,0,0,DateTimeKind.Utc);
        var left=new ResearchShadowRouter.BrokerStream(false);
        for(int i=0;i<7;i++){
            var at=t.AddMinutes(i);var r=new Row(at,2600,2600.2,2599.8,2600,.1,0,true,true);
            left.Open(r,new[]{new ResearchShadowRouter.Candidate(at,"fixture",1,10,1,2,3)});
            left.Close(r);
        }
        var cut=t.AddMinutes(7);
        var snapshot=left.ExportCheckpoint();
        Check(snapshot.Active.Length>0&&snapshot.History.Length>0,"router-active-and-settled-trials-at-cut");
        var right=new ResearchShadowRouter.BrokerStream(false);right.ImportCheckpoint(Round(snapshot),cut);
        Check(Json(snapshot)==Json(right.ExportCheckpoint()),"router-active-restore-exact");
        for(int i=7;i<15;i++){
            var at=t.AddMinutes(i);var r=new Row(at,2600,2600.2,2599.8,2600,.1,0,true,true);
            var candidate=new[]{new ResearchShadowRouter.Candidate(at,"fixture",1,10,1,2,3)};
            if(Json(left.Open(r,candidate))!=Json(right.Open(r,candidate)))throw new Exception("ROUTER_DECISION_DIVERGENCE");
            left.Close(r);right.Close(r);
        }
        Check(Json(left.ExportCheckpoint())==Json(right.ExportCheckpoint()),"router-active-history-suffix-exact");
    }
    internal static void Run()
    {
        RouterFixture();
        var start=new DateTime(2025,1,6,0,0,0,DateTimeKind.Utc);
        var daily=new F3mDailyFeed(start);
        var signal=new BrokerNativeSignals(daily);
        BrokerNativeSignals? restored=null;
        F3mDailyFeed? restoredDaily=null;
        const int cut=120017,end=135017;
        var rng=new Random(1551);var btcRng=new Random(991);double a=1.1,b=2600,c=50000;
        int seed=0,eur=0,xau=0,btc=0,suffixSeed=0,suffixEur=0,suffixXau=0,suffixBtc=0;
        long bytes=0;
        for(int i=0;i<end;i++){
            var t=start.AddMinutes(i);
            if(i==cut){
                var snapshot=signal.ExportCheckpoint(t);
                restoredDaily=F3mDailyFeed.ImportCheckpoint(Round(daily.ExportCheckpoint()));
                restored=new BrokerNativeSignals(restoredDaily);
                restored.ImportCheckpoint(Round(snapshot),t);
                Check(Json(snapshot)==Json(restored.ExportCheckpoint(t)),"all-native-signal-state-equal-at-cut");
                bytes=System.Text.Encoding.UTF8.GetByteCount(Json(snapshot));
                Reject(()=>new BrokerNativeSignals(F3mDailyFeed.ImportCheckpoint(Round(daily.ExportCheckpoint())),2013).ImportCheckpoint(snapshot,t),"profile-identity-mismatch-rejected");
            }
            double d=(rng.NextDouble()-.5)*.0005,aa=a+d,bb=b+1000*d+(rng.NextDouble()-.5)*.15,cc=c+(i%4320<240?5:.1)+(btcRng.NextDouble()-.5)*.2;
            Row? e=i%211==0?null:new Row(t,a,Math.Max(a,aa)+.00005,Math.Min(a,aa)-.00005,aa,.00001,0,true,true);
            Row? x=i%503==0?null:new Row(t,b,Math.Max(b,bb)+.1,Math.Min(b,bb)-.1,bb,.26,0,true,true);
            Row? z=i%307==0?null:new Row(t,c,Math.Max(c,cc)+10,Math.Min(c,cc)-10,cc,12,0,true,true);
            a=aa;b=bb;c=cc;
            var r=signal.Open(t,e,x,z);
            signal.Close(t,e,x,z);
            seed+=r.Seeds.Length;eur+=r.Eur!=null?1:0;xau+=r.Xau!=null?1:0;btc+=r.Btc!=null?1:0;
            if(restored!=null){
                var rr=restored.Open(t,e,x,z);restored.Close(t,e,x,z);
                if(Decisions(r)!=Decisions(rr))throw new Exception("NATIVE_SIGNAL_SUFFIX_DIVERGENCE_"+i);
                suffixSeed+=r.Seeds.Length;suffixEur+=r.Eur!=null?1:0;suffixXau+=r.Xau!=null?1:0;suffixBtc+=r.Btc!=null?1:0;
            }
        }
        Check(seed>0&&eur+xau+btc>0,"nonempty-native-seed-and-growth");
        Check(suffixSeed>0&&suffixEur+suffixXau>0&&suffixBtc>0,"nonempty-native-suffix-including-btc");
        var boundary=start.AddMinutes(end);
        Check(Json(signal.ExportCheckpoint(boundary))==Json(restored!.ExportCheckpoint(boundary)),"all-native-signal-suffix-state-exact");
        Check(Json(daily.ExportCheckpoint())==Json(restoredDaily!.ExportCheckpoint()),"daily-suffix-state-exact");
        Console.WriteLine($"F3M_GROWTH_CHECKPOINT_RESULT minutes={end} suffixMinutes={end-cut} seed={seed} eur={eur} xau={xau} btc={btc} suffixSeed={suffixSeed} suffixEur={suffixEur} suffixXau={suffixXau} suffixBtc={suffixBtc} snapshotBytes={bytes} walletSerialized=false liveQualified=false");
    }
}
