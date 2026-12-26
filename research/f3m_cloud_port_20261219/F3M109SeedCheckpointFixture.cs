using System.Text.Json;
using System.Text.Json.Serialization;

internal static class F3M109SeedCheckpointFixture
{
    static readonly JsonSerializerOptions Options=new(){NumberHandling=JsonNumberHandling.AllowNamedFloatingPointLiterals};
    static readonly DateTime Start=new(2025,1,6,0,0,0,DateTimeKind.Utc);
    static string Json<T>(T value)=>JsonSerializer.Serialize(value,Options);
    static T Round<T>(T value)=>JsonSerializer.Deserialize<T>(Json(value),Options)!;
    static void Check(bool condition,string name){if(!condition)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action action,string name){try{action();}catch(InvalidDataException){Check(true,name);return;}catch(ArgumentException){Check(true,name);return;}catch(InvalidOperationException){Check(true,name);return;}throw new Exception("EXPECTED_REJECTION_"+name);}
    static F3mNativeSeedAdmission NewSeed()=>new("resource:Source15Profile","resource:Cp117Profile");
    static string Step(F3mNativeSeedAdmission s,F3mSource15.Minute? eur,F3mSource15.Minute? xau,DateTime at)
    {
        var points=s.Open(eur,xau);s.CloseObserved(eur,xau,at.AddMinutes(1));return Json(points);
    }
    internal static void Run()
    {
        const int cutoff=120017,end=135017;
        var raw=new F3mSource15();
        var seed=NewSeed();
        F3mSource15? recoveredRaw=null;
        F3mNativeSeedAdmission? recoveredSeed=null;
        F3mSource15.Checkpoint? rawCheck=null;
        F3mNativeSeedAdmission.FullCheckpoint? seedCheck=null;
        var rng=new Random(1551);double a=1.1,b=2600;
        int rawSignals=0,seedSignals=0,suffixSignals=0,suffixSeedSignals=0,closedMinutes=0;
        long checkpointBytes=0;
        for(int i=0;i<end;i++){
            var t=Start.AddMinutes(i);
            if(i==cutoff){
                rawCheck=raw.ExportCheckpoint();
                seedCheck=seed.ExportFullCheckpoint(t);
                recoveredRaw=new F3mSource15();recoveredRaw.ImportCheckpoint(Round(rawCheck),t);
                recoveredSeed=NewSeed();recoveredSeed.ImportFullCheckpoint(Round(seedCheck),t);
                Check(Json(rawCheck)==Json(recoveredRaw.ExportCheckpoint()),"source15-exact-state-at-interruption");
                Check(Json(seedCheck)==Json(recoveredSeed.ExportFullCheckpoint(t)),"seed-risk-and-generator-state-at-interruption");
                checkpointBytes=System.Text.Encoding.UTF8.GetByteCount(Json(seedCheck));
                Check(rawCheck.Symbols.Any(s=>s.Frames.Any(f=>f.Pending!=null)),"partial-aggregate-state-covered");
                Check(rawCheck.Symbols.Any(s=>s.Cross.Returns.Any(r=>double.IsNaN(r.Peer)||double.IsNaN(r.Own))),"missing-peer-NaN-state-covered");
            }
            double d=(rng.NextDouble()-.5)*.0005,c=a+d,x=b+1000*d+(rng.NextDouble()-.5)*.15;
            F3mSource15.Minute? e=i%211==0||(i>=cutoff-45&&i<cutoff-15)?null:new(t,a,Math.Max(a,c)+.00005,Math.Min(a,c)-.00005,c,.00001);
            F3mSource15.Minute? g=i%503==0?null:new(t,b,Math.Max(b,x)+.1,Math.Min(b,x)-.1,x,.26);
            a=c;b=x;
            if(e==null&&g==null)continue;
            closedMinutes++;
            var signals=raw.Step(e,g);var points=seed.Open(e,g);seed.CloseObserved(e,g,t.AddMinutes(1));
            rawSignals+=signals.Length;seedSignals+=points.Length;
            if(recoveredRaw!=null){
                suffixSignals+=signals.Length;suffixSeedSignals+=points.Length;
                if(!signals.SequenceEqual(recoveredRaw.Step(e,g)))throw new Exception("SOURCE15_SUFFIX_DIVERGENCE_"+i);
                if(Json(points)!=Step(recoveredSeed!,e,g,t))throw new Exception("SEED_SUFFIX_DIVERGENCE_"+i);
            }
        }
        Check(rawSignals>0&&seedSignals>0,"nonempty-native-signals-and-seed-decisions");
        Check(suffixSignals>0&&suffixSeedSignals>0,"nonempty-native-suffix-decisions");
        Check(Json(raw.ExportCheckpoint())==Json(recoveredRaw!.ExportCheckpoint()),"source15-suffix-state-exact");
        Check(Json(seed.ExportFullCheckpoint(Start.AddMinutes(end)))==Json(recoveredSeed!.ExportFullCheckpoint(Start.AddMinutes(end))),"seed-risk-and-generator-suffix-exact");
        var bad=rawCheck!;
        Reject(()=>new F3mSource15().ImportCheckpoint(bad,Start.AddMinutes(cutoff-10)),"source15-future-boundary-rejected");
        var symbol=bad.Symbols[0];var frames=symbol.Frames.ToArray();
        frames[0]=frames[0] with{Count=frames[0].Count+1};
        var symbols=bad.Symbols.ToArray();symbols[0]=symbol with{Frames=frames};
        Reject(()=>new F3mSource15().ImportCheckpoint(bad with{Symbols=symbols},Start.AddMinutes(cutoff)),"source15-frame-count-tamper");
        Reject(()=>NewSeed().ImportFullCheckpoint(seedCheck! with{Risk=seedCheck!.Risk with{GeometryHash="wrong"}},Start.AddMinutes(cutoff)),"seed-profile-identity-rejected");
        var opened=new F3mSource15();opened.Open(new(Start,1.1,.00001),null);
        Reject(()=>opened.ExportCheckpoint(),"checkpoint-while-minute-open-rejected");
        Console.WriteLine($"F3M_SEED_CHECKPOINT_RESULT rawSignals={rawSignals} seedSignals={seedSignals} suffixRaw={suffixSignals} suffixSeed={suffixSeedSignals} minutes={closedMinutes} snapshotBytes={checkpointBytes} nativeWalletStateSerialized=false liveQualified=false");
    }
}
