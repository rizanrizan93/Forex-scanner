using System.Security.Cryptography;
using System.Text.Json;

namespace Rizan.CTrader.CheckpointResearch;

// The journal verifier must supply this from an independently verified prefix;
// it must never be populated from the checkpoint itself.
internal sealed record VerifiedBoundary(
    string Stream, string AccountIdentityHash, int JournalSchema,
    string EngineSourceHash, string InputManifestHash, string JournalPrefixHash,
    long ThroughSequence, DateTime LogicalMinute, DateTime LastObserved,
    string EventKind, int EventClaims, int EventResults, int PendingPaperReceipts,
    bool MinuteOpen, string[] WalletIds);
internal sealed record CheckpointPart(string Name, string Sha256, byte[] Data);
internal sealed record CheckpointBody(int Version, VerifiedBoundary Boundary, CheckpointPart[] Parts);
internal sealed record CheckpointFile(int Version, string Sha256, byte[] Body);

// Research-only envelope. It does not serialize the native wallets, does not
// certify live parity, and must not be called by the deployed robot.
internal static class CheckpointEnvelope
{
    internal const int MaxFileBytes=64*1024*1024;
    private const int MaxPartBytes=8*1024*1024;
    private static readonly string[] GlobalParts={
        "robot-cursor","broker-reconciliation","funding","drawdown","daily-feed",
        "signals","selector-evidence","cohort-plan","quote-ingress","receipt-latency"
    };
    internal static string Hash(byte[] value)=>Convert.ToHexString(SHA256.HashData(value)).ToLowerInvariant();
    private static bool Digest(string s)=>s!=null&&s.Length==64&&s.All(c=>c is >= '0' and <= '9' or >= 'a' and <= 'f');
    private static void ValidateBoundary(VerifiedBoundary b)
    {
        if(b==null||string.IsNullOrWhiteSpace(b.Stream)||b.JournalSchema!=4||
            !Digest(b.AccountIdentityHash)||!Digest(b.EngineSourceHash)||!Digest(b.InputManifestHash)||!Digest(b.JournalPrefixHash)||
            b.ThroughSequence<=0||b.LogicalMinute.Kind!=DateTimeKind.Utc||b.LastObserved.Kind!=DateTimeKind.Utc||
            b.LogicalMinute.Ticks%TimeSpan.TicksPerMinute!=0||b.LastObserved<b.LogicalMinute||
            b.EventKind is not ("Close" or "Gap")||b.MinuteOpen||
            b.EventClaims<0||b.EventResults!=b.EventClaims||b.PendingPaperReceipts!=0||
            b.WalletIds==null||b.WalletIds.Length<2||b.WalletIds.Length>256||
            b.WalletIds.Any(x=>string.IsNullOrWhiteSpace(x)||x.Length>256)||
            b.WalletIds.Distinct(StringComparer.Ordinal).Count()!=b.WalletIds.Length)
            throw new InvalidDataException("CHECKPOINT_BOUNDARY_UNVERIFIED_OR_INCOMPLETE");
    }
    internal static string[] RequiredParts(VerifiedBoundary boundary)
    {
        ValidateBoundary(boundary);
        return GlobalParts.Concat(boundary.WalletIds.SelectMany(id=>new[]{"wallet:"+id,"scope:"+id}))
            .OrderBy(x=>x,StringComparer.Ordinal).ToArray();
    }
    private static void ValidateParts(CheckpointBody b)
    {
        var required=RequiredParts(b.Boundary);
        if(b.Version!=1||b.Parts==null||b.Parts.Length!=required.Length)
            throw new InvalidDataException("CHECKPOINT_COMPONENT_SET_INCOMPLETE");
        for(int i=0;i<b.Parts.Length;i++){
            var p=b.Parts[i];
            if(p==null||p.Name!=required[i]||p.Data==null||p.Data.Length==0||p.Data.Length>MaxPartBytes||
                !Digest(p.Sha256)||Hash(p.Data)!=p.Sha256)
                throw new InvalidDataException("CHECKPOINT_COMPONENT_MISSING_OR_CORRUPT");
        }
    }
    internal static byte[] Encode(VerifiedBoundary boundary,IReadOnlyDictionary<string,byte[]> parts)
    {
        var required=RequiredParts(boundary);
        if(parts.Count!=required.Length||required.Any(k=>!parts.ContainsKey(k)))
            throw new InvalidDataException("CHECKPOINT_COMPONENT_SET_INCOMPLETE");
        if(parts.Values.Any(p=>p==null||p.Length==0||p.Length>MaxPartBytes)||
            parts.Values.Sum(p=>(long)p.Length)>MaxFileBytes/2)
            throw new InvalidDataException("CHECKPOINT_COMPONENT_SIZE");
        var body=new CheckpointBody(1,boundary,
            required.Select(k=>new CheckpointPart(k,Hash(parts[k]),parts[k])).ToArray());
        ValidateParts(body);
        var payload=JsonSerializer.SerializeToUtf8Bytes(body);
        var result=JsonSerializer.SerializeToUtf8Bytes(new CheckpointFile(1,Hash(payload),payload));
        if(result.Length>MaxFileBytes)throw new InvalidDataException("CHECKPOINT_FILE_SIZE");
        return result;
    }
    internal static CheckpointBody Decode(byte[] bytes,VerifiedBoundary expected)
    {
        ValidateBoundary(expected);
        if(bytes==null||bytes.Length==0||bytes.Length>MaxFileBytes)
            throw new InvalidDataException("CHECKPOINT_FILE_SIZE");
        var file=JsonSerializer.Deserialize<CheckpointFile>(bytes)??throw new InvalidDataException("CHECKPOINT_FILE_EMPTY");
        if(file.Version!=1||file.Body==null||!Digest(file.Sha256)||Hash(file.Body)!=file.Sha256)
            throw new InvalidDataException("CHECKPOINT_FILE_CORRUPT");
        var body=JsonSerializer.Deserialize<CheckpointBody>(file.Body)??throw new InvalidDataException("CHECKPOINT_BODY_EMPTY");
        ValidateParts(body);
        // Explicit anchor equality, including ordered wallet identities.
        // Even a correctly re-hashed checkpoint for a different prefix must fail.
        var actual=body.Boundary;
        if(!actual.WalletIds.SequenceEqual(expected.WalletIds,StringComparer.Ordinal)||
            (actual with {WalletIds=expected.WalletIds})!=expected)
            throw new InvalidDataException("CHECKPOINT_PREFIX_OR_IDENTITY_MISMATCH");
        return body;
    }
    // Prototype atomic publication to a test directory only. A production
    // implementation still needs durable VPS storage, lease fencing, a verified
    // prefix anchor and directory fsync/rollback semantics for that filesystem.
    internal static void PublishFixture(string path,byte[] bytes,VerifiedBoundary expected,Action? beforeCommit=null)
    {
        Decode(bytes,expected);
        var temporary=path+"."+Guid.NewGuid().ToString("N")+".tmp";
        try{
            using(var f=new FileStream(temporary,FileMode.CreateNew,FileAccess.Write,FileShare.None)){
                f.Write(bytes);f.Flush(true);
            }
            beforeCommit?.Invoke();
            File.Move(temporary,path,true);
        }
        finally{if(File.Exists(temporary))File.Delete(temporary);}
    }
}
