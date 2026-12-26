using System.Text;
using System.Text.Json;
using Rizan.CTrader;
using Rizan.CTrader.CheckpointResearch;

internal static class CheckpointFixture
{
    private static readonly DateTime T=new(2026,1,1,0,0,0,DateTimeKind.Utc);
    private static int passed;
    private static void Check(bool ok,string name)
    {
        if(!ok)throw new Exception(name);
        passed++;Console.WriteLine("PASS "+name);
    }
    private static void Reject(Action test,string name)
    {
        try{test();}catch(InvalidDataException){Check(true,name);return;}catch(JsonException){Check(true,name);return;}
        throw new Exception("EXPECTED_REJECTION_"+name);
    }
    private static string Serialize(FundingLifecycle value)=>JsonSerializer.Serialize(value.ExportCheckpoint());
    private static FundingLifecycle RoundTrip(FundingLifecycle value)=>
        FundingLifecycle.ImportCheckpoint(JsonSerializer.Deserialize<FundingCheckpoint>(Serialize(value))!);
    private static void Funding()
    {
        var baseline=new FundingBaseline(0,0,new long[]{100},T);
        var original=new FundingLifecycle(baseline);
        var d1=new ExternalCashFlow(101,T.AddMinutes(1),50,50,50);
        original.Observe(50,T.AddMinutes(1),new[]{d1});
        original.Observe(40,T.AddMinutes(2),Array.Empty<ExternalCashFlow>());
        var restored=RoundTrip(original);
        Check(Serialize(original)==Serialize(restored),"funding-round-trip-bit-exact");
        Check(restored.HasSeen(100)&&restored.HasSeen(101),"baseline-and-receipt-identity");
        Check(restored.Observe(40,T.AddMinutes(2),new[]{d1}).Length==0,"duplicate-receipt-not-applied");
        var d2=new ExternalCashFlow(102,T.AddMinutes(3),50,100,90);
        var withdrawal=new ExternalCashFlow(103,T.AddMinutes(5),-20,80,70);
        foreach(var wallet in new[]{original,restored}){
            wallet.Observe(90,T.AddMinutes(3),new[]{d2});
            wallet.Observe(110,T.AddMinutes(4),Array.Empty<ExternalCashFlow>());
            wallet.Observe(70,T.AddMinutes(5),new[]{withdrawal});
            wallet.Observe(60,T.AddMinutes(6),Array.Empty<ExternalCashFlow>());
        }
        Check(Serialize(original)==Serialize(restored)&&restored.NetContribution==80,"funding-and-dd-exact-continuation");
        var checkpoint=restored.ExportCheckpoint();
        Reject(()=>FundingLifecycle.ImportCheckpoint(checkpoint with {NetContribution=999}),"funding-total-tamper");
        Reject(()=>FundingLifecycle.ImportCheckpoint(checkpoint with {LastFlowId=999}),"funding-cursor-tamper");
        Reject(()=>FundingLifecycle.ImportCheckpoint(checkpoint with {Seen=new[]{d1,d1}}),"funding-duplicate-tamper");
        Reject(()=>restored.Observe(60,T.AddMinutes(7),new[]{d2 with {Amount=5}}),"changed-receipt-after-restore");
        Reject(()=>restored.Observe(60,T.AddMinutes(7),new[]{d1 with {Id=100}}),"baseline-receipt-after-restore");
        var unknown=new FundingLifecycle(new FundingBaseline(50,50,Array.Empty<long>(),T));
        unknown.Observe(100,T.AddMinutes(1),new[]{new ExternalCashFlow(1,T.AddMinutes(1),50,100,null)});
        Check(RoundTrip(unknown).AdjustedMaximumDrawdown==null,"unknown-dd-remains-unknown");
        var empty=new FundingLifecycle(baseline);
        Check(Serialize(empty)==Serialize(RoundTrip(empty)),"zero-balance-checkpoint");
    }
    private static void Envelope()
    {
        string D(string s)=>CheckpointEnvelope.Hash(Encoding.UTF8.GetBytes(s));
        var b=new VerifiedBoundary("synthetic-stream",D("account"),4,D("pinned-source"),D("input"),
            D("verified-prefix"),1711102,T.AddMinutes(1),T.AddMinutes(1),"Close",1,1,0,false,
            Enumerable.Range(0,25).Select(i=>"synthetic-wallet-"+i).ToArray());
        var parts=CheckpointEnvelope.RequiredParts(b).ToDictionary(k=>k,k=>Encoding.UTF8.GetBytes("synthetic-only:"+k));
        var encoded=CheckpointEnvelope.Encode(b,parts);
        Check(CheckpointEnvelope.Decode(encoded,b).Parts.Length==60,"all-25-wallet-and-scope-sections");
        Reject(()=>CheckpointEnvelope.Decode(encoded,b with {ThroughSequence=b.ThroughSequence+1}),"wrong-sequence");
        Reject(()=>CheckpointEnvelope.Decode(encoded,b with {JournalPrefixHash=D("other")}),"wrong-prefix");
        Reject(()=>CheckpointEnvelope.Decode(encoded,b with {EngineSourceHash=D("other")}),"wrong-source");
        Reject(()=>CheckpointEnvelope.Decode(encoded,b with {AccountIdentityHash=D("other")}),"wrong-account");
        Reject(()=>CheckpointEnvelope.Decode(encoded,b with {WalletIds=b.WalletIds.Reverse().ToArray()}),"wrong-wallet-order");
        Reject(()=>CheckpointEnvelope.Encode(b with {EventResults=0},parts),"unmatched-claim");
        Reject(()=>CheckpointEnvelope.Encode(b with {MinuteOpen=true},parts),"open-minute");
        Reject(()=>CheckpointEnvelope.Encode(b with {PendingPaperReceipts=1},parts),"pending-paper-receipt");
        var incomplete=parts.Where(p=>p.Key!="wallet:synthetic-wallet-24").ToDictionary(p=>p.Key,p=>p.Value);
        Reject(()=>CheckpointEnvelope.Encode(b,incomplete),"missing-wallet");
        Reject(()=>CheckpointEnvelope.Decode(encoded.Take(encoded.Length/2).ToArray(),b),"truncated-file");
        var outer=JsonSerializer.Deserialize<CheckpointFile>(encoded)!;
        var tampered=(byte[])outer.Body.Clone();tampered[^1]^=1;
        Reject(()=>CheckpointEnvelope.Decode(JsonSerializer.SerializeToUtf8Bytes(outer with {Body=tampered}),b),"body-integrity");
        var dir=Path.Combine(Path.GetTempPath(),"f3m-checkpoint-fixture-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        try{
            var path=Path.Combine(dir,"checkpoint.bin");
            CheckpointEnvelope.PublishFixture(path,encoded,b);
            var next=b with {ThroughSequence=b.ThroughSequence+1,JournalPrefixHash=D("next")};
            var nextEncoded=CheckpointEnvelope.Encode(next,parts);
            try{CheckpointEnvelope.PublishFixture(path,nextEncoded,next,()=>throw new IOException("synthetic-interruption-before-publish"));throw new Exception("EXPECTED_INTERRUPTION");}
            catch(IOException){}
            Check(File.ReadAllBytes(path).SequenceEqual(encoded),"interrupted-publish-retains-prior");
            CheckpointEnvelope.PublishFixture(path,nextEncoded,next);
            Check(CheckpointEnvelope.Decode(File.ReadAllBytes(path),next).Boundary.ThroughSequence==next.ThroughSequence,"atomic-replacement");
        }finally{Directory.Delete(dir,true);}
    }
    public static void Main()
    {
        Funding();Envelope();
        Console.WriteLine($"F3M_CHECKPOINT_FIXTURE_RESULT passed={passed} nativeWalletStateSerialized=false actualCloudRecoveryTested=false liveQualified=false");
    }
}
