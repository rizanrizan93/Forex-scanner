using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;

namespace Rizan.F3m;

internal sealed partial class PortfolioBridgeClient
{
    internal async Task<JsonElement> CheckpointExchange(string stream,object payload,string expected,CancellationToken cancel){
        var r=await Exchange(payload,expected,cancel);
        if(r.GetProperty("stream").GetString()!=stream)throw new InvalidDataException("CHECKPOINT_STREAM_MISMATCH");
        return r;
    }
}

internal sealed class F3mCheckpointWire
{
    internal const int Chunk=128*1024,MaxCompressed=16*1024*1024,MaxDecoded=96*1024*1024;
    readonly PortfolioRecoveryConnection session;
    readonly string stream;
    internal sealed record Certificate(long Sequence,string Digest,DateTime Boundary,DateTime Observed);
    internal sealed record Manifest(long Head,string Upload,Certificate Prefix,string Schema,int Size,string Sha,int Parts);
    internal F3mCheckpointWire(PortfolioRecoveryConnection session,string stream){this.session=session;this.stream=stream;}
    static bool Digest(string? t)=>t is {Length:64}&&t.All(x=>x is >= '0' and <= '9' or >= 'a' and <= 'f');
    static string Hash(byte[] data)=>Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant();
    static DateTime Clock(JsonElement e,string name){
        var t=e.GetProperty(name).GetDateTime();
        if(t.Kind!=DateTimeKind.Utc)throw new InvalidDataException("CHECKPOINT_CLOCK");
        return t;
    }
    static string Id(JsonElement e,string name)=>e.GetProperty(name).GetString()??throw new InvalidDataException("CHECKPOINT_ID");
    static void Need(bool condition,string reason){if(!condition)throw new InvalidDataException(reason);}
    async Task<JsonElement> Request(object request,string expected,CancellationToken cancel){
        // Transport retry only for these idempotent, lease-fenced checkpoint operations.
        // None invokes broker requests or changes the financial journal.
        for(int i=0;;i++){
            try{return await session.Client.CheckpointExchange(stream,request,expected,cancel);}
            catch(Exception e) when(i==0&&!cancel.IsCancellationRequested&&e is IOException or System.Net.WebSockets.WebSocketException or OperationCanceledException){
                await session.Reconnect(cancel);
            }
        }
    }
    internal async Task<Certificate?> Certify(long target,int pageBudget,CancellationToken cancel){
        Need(target>0&&pageBudget>0,"CHECKPOINT_CERTIFY_ARGUMENT");
        long previous=-1;
        for(int i=0;i<pageBudget;i++){
            var r=await Request(new{type="checkpoint_certify",stream,target},"checkpoint_certified",cancel);
            long through=r.GetProperty("through").GetInt64();
            Need(through>previous&&through<=target&&r.GetProperty("target").GetInt64()==target,"CHECKPOINT_CERT_CURSOR");
            previous=through;
            if(!r.GetProperty("complete").GetBoolean()){Need(through<target,"CHECKPOINT_CERT_INCOMPLETE");continue;}
            var digest=Id(r,"digest");var boundary=Clock(r,"boundary");var observed=Clock(r,"observed");
            Need(through==target&&Digest(digest)&&boundary.Ticks%TimeSpan.TicksPerMinute==0&&observed>=boundary,"CHECKPOINT_CERTIFICATE");
            return new(target,digest,boundary,observed);
        }
        return null; // Prefix progress persists remotely; do not stall the actor indefinitely.
    }
    internal async Task<Manifest?> Latest(string schema,CancellationToken cancel){
        Need(Digest(schema),"CHECKPOINT_SCHEMA");
        var r=await Request(new{type="checkpoint_latest",stream},"checkpoint_metadata",cancel);
        long head=r.GetProperty("head").GetInt64();var e=r.GetProperty("checkpoint");
        if(e.ValueKind==JsonValueKind.Null)return null;
        var upload=Id(e,"upload");var sequence=e.GetProperty("sequence").GetInt64();
        var digest=Id(e,"digest");var boundary=Clock(e,"boundary");var observed=Clock(e,"observed");
        var schemaId=Id(e,"schema_id");var size=e.GetProperty("size").GetInt32();var sha=Id(e,"sha");var parts=e.GetProperty("parts").GetInt32();
        Need(head>=sequence&&sequence>0&&upload.Length==32&&upload.All(Uri.IsHexDigit)&&Digest(digest)&&
            boundary.Ticks%TimeSpan.TicksPerMinute==0&&observed>=boundary&&schema==schemaId&&size>0&&size<=MaxCompressed&&
            Digest(sha)&&parts==(size+Chunk-1)/Chunk,"CHECKPOINT_MANIFEST");
        return new(head,upload,new(sequence,digest,boundary,observed),schemaId,size,sha,parts);
    }
    // Only one stage is held by a serialized actor. Between Pump calls the
    // financial journal may continue appending; the server keeps this prefix.
    internal sealed class UploadState{
        internal readonly Certificate Prefix;internal readonly string Upload;
        internal readonly byte[] Payload;internal readonly int Parts;internal int Next;
        internal UploadState(Certificate prefix,string upload,byte[] payload,int parts){Prefix=prefix;Upload=upload;Payload=payload;Parts=parts;}
    }
    internal async Task<UploadState> BeginUpload(Certificate prefix,string schema,byte[] payload,CancellationToken cancel){
        Need(Digest(schema)&&Digest(prefix.Digest)&&prefix.Sequence>0&&prefix.Boundary.Kind==DateTimeKind.Utc&&
            prefix.Boundary.Ticks%TimeSpan.TicksPerMinute==0&&prefix.Observed.Kind==DateTimeKind.Utc&&prefix.Observed>=prefix.Boundary&&
            payload.Length>0&&payload.Length<=MaxCompressed,"CHECKPOINT_PUBLISH_ARGUMENT");
        var upload=Guid.NewGuid().ToString("N");int parts=(payload.Length+Chunk-1)/Chunk;
        var r=await Request(new{type="checkpoint_begin",stream,sequence=prefix.Sequence,digest=prefix.Digest,
            boundary=prefix.Boundary,observed=prefix.Observed,schema_id=schema,size=payload.Length,sha=Hash(payload),upload},"checkpoint_begun",cancel);
        Need(Id(r,"upload")==upload&&r.GetProperty("parts").GetInt32()==parts,"CHECKPOINT_BEGIN_ACK");
        return new(prefix,upload,payload,parts);
    }
    internal async Task<bool> Pump(UploadState stage,CancellationToken cancel){
        // One network request per call; never a burst of chunks on an order path.
        var upload=stage.Upload;int part=stage.Next;JsonElement r;
        Need(part>=0&&part<=stage.Parts,"CHECKPOINT_STAGE_CURSOR");
        if(part<stage.Parts){
            var payload=stage.Payload;
            string data=Convert.ToBase64String(payload,part*Chunk,Math.Min(Chunk,payload.Length-part*Chunk));
            r=await Request(new{type="checkpoint_put",stream,upload,part,data},"checkpoint_staged",cancel);
            Need(Id(r,"upload")==upload&&r.GetProperty("part").GetInt32()==part,"CHECKPOINT_PART_ACK");
            stage.Next++;
            return false;
        }
        r=await Request(new{type="checkpoint_publish",stream,upload},"checkpoint_published",cancel);
        Need(Id(r,"upload")==upload&&r.GetProperty("sequence").GetInt64()==stage.Prefix.Sequence&&
            Id(r,"digest")==stage.Prefix.Digest&&r.GetProperty("published").GetBoolean(),"CHECKPOINT_PUBLISH_ACK");
        return true;
    }
    internal async Task Publish(Certificate prefix,string schema,byte[] payload,CancellationToken cancel){
        var stage=await BeginUpload(prefix,schema,payload,cancel);
        while(!await Pump(stage,cancel)){}
    }
    internal async Task<T> Load<T>(Manifest m,CancellationToken cancel){
        Need(m.Size>0&&m.Size<=MaxCompressed&&m.Parts==(m.Size+Chunk-1)/Chunk,"CHECKPOINT_PAYLOAD_SIZE");
        var data=new byte[m.Size];
        for(int i=0;i<m.Parts;i++){
            var r=await Request(new{type="checkpoint_part",stream,upload=m.Upload,part=i},"checkpoint_data",cancel);
            Need(Id(r,"upload")==m.Upload&&r.GetProperty("part").GetInt32()==i,"CHECKPOINT_READ_IDENTITY");
            var encoded=Id(r,"data");Need(encoded.Length<=4*((Chunk+2)/3),"CHECKPOINT_READ_SIZE");
            var part=Convert.FromBase64String(encoded);
            int offset=i*Chunk;
            Need(part.Length==Math.Min(Chunk,m.Size-offset),"CHECKPOINT_PART_SIZE");
            part.CopyTo(data,offset);
        }
        Need(Hash(data)==m.Sha,"CHECKPOINT_PAYLOAD_DIGEST");
        return Decode<T>(data);
    }

    // Gzip serialized as a stream; fail closed on compressed or decoded limit.
    internal static byte[] Encode<T>(T value){
        using var target=new MemoryStream();
        using(var bounded=new LimitStream(target,MaxCompressed))
        using(var gzip=new GZipStream(bounded,CompressionLevel.Fastest,leaveOpen:true))
        using(var input=new LimitStream(gzip,MaxDecoded))
            JsonSerializer.Serialize(input,value,global::F3mDurableJson.Options);
        return target.ToArray();
    }
    internal static T Decode<T>(byte[] bytes){
        Need(bytes.Length>0&&bytes.Length<=MaxCompressed,"CHECKPOINT_COMPRESSED_LIMIT");
        using var source=new MemoryStream(bytes,false);
        using var gzip=new GZipStream(source,CompressionMode.Decompress);
        using var bounded=new LimitStream(gzip,MaxDecoded);
        return JsonSerializer.Deserialize<T>(bounded,global::F3mDurableJson.Options)??throw new InvalidDataException("CHECKPOINT_NULL");
    }
    sealed class LimitStream:Stream{
        readonly Stream inner;readonly long limit;long count;
        internal LimitStream(Stream inner,long limit){this.inner=inner;this.limit=limit;}
        void Count(int n){count=checked(count+n);Need(count<=limit,"CHECKPOINT_STREAM_LIMIT");}
        public override int Read(byte[] b,int o,int n){int r=inner.Read(b,o,n);Count(r);return r;}
        public override int Read(Span<byte> b){int r=inner.Read(b);Count(r);return r;}
        public override void Write(byte[] b,int o,int n){Count(n);inner.Write(b,o,n);}
        public override void Write(ReadOnlySpan<byte> b){Count(b.Length);inner.Write(b);}
        public override void Flush()=>inner.Flush();
        public override bool CanRead=>inner.CanRead;public override bool CanWrite=>inner.CanWrite;public override bool CanSeek=>false;
        public override long Length=>throw new NotSupportedException();public override long Position{get=>count;set=>throw new NotSupportedException();}
        public override long Seek(long o,SeekOrigin s)=>throw new NotSupportedException();
        public override void SetLength(long n)=>throw new NotSupportedException();
        // Deliberately leaves the independently scoped underlying stream open.
    }
}
