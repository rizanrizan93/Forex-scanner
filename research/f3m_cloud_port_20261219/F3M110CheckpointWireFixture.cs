using System.Text.Json;
using System.Security.Cryptography;
using Rizan.F3m;

internal static class F3M110CheckpointWireFixture
{
    static void Check(bool ok,string name){if(!ok)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action action,string name){
        try{action();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);
    }
    sealed record Payload(string Label,byte[] Bytes);
    sealed class Backend
    {
        internal readonly Dictionary<int,string> Parts=new();
        internal readonly List<long> Reads=new();
        internal string Schema="",Digest=new string('a',64),Sha="",Upload="";
        internal int Size,PartCount;internal bool Published,Tamper;
        internal long Sequence=91,Head=92;
        internal DateTime Boundary=new(2026,12,26,0,1,0,DateTimeKind.Utc);
        internal DateTime Observed=>Boundary.AddTicks(659);
    }
    sealed class Wire:IPortfolioWire{
        readonly Backend b;internal Wire(Backend b)=>this.b=b;
        public Task Connect(Uri endpoint,CancellationToken cancel)=>Task.CompletedTask;
        public void Dispose(){}
        public Task<string> RoundTrip(string payload,CancellationToken cancel){
            using var doc=JsonDocument.Parse(payload);var q=doc.RootElement;
            var kind=q.GetProperty("type").GetString();object reply;
            string stream="fixture_Yes_V4";
            switch(kind){
                case "hello":reply=new{type="ready",state=(object?)null,pending=Array.Empty<object>(),revision=0};break;
                case "checkpoint_certify":reply=new{type="checkpoint_certified",stream,through=b.Sequence,target=b.Sequence,complete=true,digest=b.Digest,boundary=b.Boundary,observed=b.Observed};break;
                case "checkpoint_begin":
                    b.Schema=q.GetProperty("schema_id").GetString()!;b.Upload=q.GetProperty("upload").GetString()!;
                    b.Size=q.GetProperty("size").GetInt32();b.Sha=q.GetProperty("sha").GetString()!;
                    b.PartCount=(b.Size+F3mCheckpointWire.Chunk-1)/F3mCheckpointWire.Chunk;
                    reply=new{type="checkpoint_begun",stream,upload=b.Upload,parts=b.PartCount};break;
                case "checkpoint_put":
                    int part=q.GetProperty("part").GetInt32();b.Parts[part]=q.GetProperty("data").GetString()!;
                    reply=new{type="checkpoint_staged",stream,upload=b.Upload,part};break;
                case "checkpoint_publish":
                    b.Published=true;reply=new{type="checkpoint_published",stream,upload=b.Upload,sequence=b.Sequence,digest=b.Digest,published=true};break;
                case "checkpoint_latest":
                    reply=new{type="checkpoint_metadata",stream,head=b.Head,checkpoint=b.Published?new{upload=b.Upload,sequence=b.Sequence,digest=b.Digest,boundary=b.Boundary,observed=b.Observed,schema_id=b.Schema,size=b.Size,sha=b.Sha,parts=b.PartCount}:null};break;
                case "checkpoint_part":
                    int i=q.GetProperty("part").GetInt32();var data=b.Parts[i];
                    if(b.Tamper&&i==0){var raw=Convert.FromBase64String(data);raw[0]^=1;data=Convert.ToBase64String(raw);}
                    reply=new{type="checkpoint_data",stream,upload=b.Upload,part=i,data};break;
                case "journal_read":
                    long after=q.GetProperty("after").GetInt64();b.Reads.Add(after);
                    object[] records=after<b.Head?new[]{new{sequence=after+1,record=ReplayRecord.Create("Event",new{Kind="Open"})}}:Array.Empty<object>();
                    reply=new{type="journal_page",stream,after,head=b.Head,records};break;
                default:throw new InvalidOperationException("unexpected fixture call "+kind);
            }
            return Task.FromResult(JsonSerializer.Serialize(reply));
        }
    }
    internal static void Run()=>RunAsync().GetAwaiter().GetResult();
    static async Task RunAsync(){
        using var cancel=new CancellationTokenSource(TimeSpan.FromSeconds(20));var c=cancel.Token;
        var b=new Backend();
        using var session=new PortfolioRecoveryConnection(_=>Task.FromResult(new PortfolioBridgeClient(new Uri("ws://127.0.0.1/f3m/portfolio"),TimeSpan.FromSeconds(5),new Wire(b),testLoopback:true)),"123456","fixture-not-a-real-token");
        await session.Reconnect(c);
        string schema=new('1',64);
        var wire=new F3mCheckpointWire(session,"fixture_Yes_V4");
        var certificate=await wire.Certify(b.Sequence,1,c);
        Check(certificate?.Observed==b.Observed&&certificate.Digest==b.Digest,"checkpoint-wire-exact-observed-clock");
        var bytes=new byte[420000];new Random(109).NextBytes(bytes);
        var sentinel=F3mCheckpointWire.Decode<double[]>(F3mCheckpointWire.Encode(new[]{0.0,double.NaN,1.25}));
        Check(sentinel.Length==3&&sentinel[0]==0&&double.IsNaN(sentinel[1])&&sentinel[2]==1.25,"checkpoint-wire-native-nan-roundtrip");
        bool infinityRejected=false;try{F3mCheckpointWire.Encode(double.PositiveInfinity);}catch(JsonException){infinityRejected=true;}
        Check(infinityRejected,"checkpoint-wire-infinity-reject");
        var expected=new Payload("synthetic",bytes);var encoded=F3mCheckpointWire.Encode(expected);
        await wire.Publish(certificate!,schema,encoded,c);
        Check(b.Parts.Count>1&&b.Published,"checkpoint-wire-chunked-publish");
        var manifest=(await wire.Latest(schema,c))!;
        var result=await wire.Load<Payload>(manifest,c);
        Check(result.Label==expected.Label&&result.Bytes.SequenceEqual(bytes),"checkpoint-wire-exact-gzip-roundtrip");
        b.Tamper=true;Reject(()=>wire.Load<Payload>(manifest,c).GetAwaiter().GetResult(),"checkpoint-wire-digest-reject");b.Tamper=false;
        Reject(()=>wire.Latest(new string('2',64),c).GetAwaiter().GetResult(),"checkpoint-wire-schema-reject");
        var journal=new DurableReplayJournal(session,"fixture_Yes_V4");
        int count=0;await foreach(var record in journal.RestoreFrom(manifest.Prefix.Sequence,manifest.Head,c))count++;
        Check(count==1&&journal.Sequence==92&&b.Reads.SequenceEqual(new[]{91L}),"checkpoint-journal-only-suffix");
        var invalid=new DurableReplayJournal(session,"fixture_Yes_V4");
        Reject(()=>Drain(invalid,91,93,c),"checkpoint-journal-head-mismatch");
        Console.WriteLine($"F3M110_CHECKPOINT_WIRE_RESULT bytes={encoded.Length} parts={b.Parts.Count} suffix=1 broker=false liveQualified=false");
    }
    static void Drain(DurableReplayJournal journal,long cursor,long head,CancellationToken c)=>Task.Run(async()=>{await foreach(var item in journal.RestoreFrom(cursor,head,c)){}},c).GetAwaiter().GetResult();
}
