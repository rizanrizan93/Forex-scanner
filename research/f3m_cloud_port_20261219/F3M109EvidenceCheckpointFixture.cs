using System.Text.Json;
using Rizan.Research.V3;

internal static class EvidenceCheckpointFixture
{
    private static readonly DateTime T=new(2026,1,1,0,0,0,DateTimeKind.Utc);
    private static int passed;
    private static string Json<TValue>(TValue value)=>JsonSerializer.Serialize(value);
    private static TValue Round<TValue>(TValue value)=>JsonSerializer.Deserialize<TValue>(Json(value))!;
    private static void Check(bool ok,string name)
    {
        if(!ok)throw new Exception(name);
        passed++;Console.WriteLine("PASS "+name);
    }
    private static void Reject(Action test,string name)
    {
        try{test();}catch(InvalidDataException){Check(true,name);return;}
        catch(ArgumentException){Check(true,name);return;}
        catch(InvalidOperationException){Check(true,name);return;}
        throw new Exception("EXPECTED_REJECTION_"+name);
    }

    private static void Daily()
    {
        var initialGate=new D1HandoffGate();
        initialGate.Observe(new(T.AddDays(-1),105,100),T);
        var original=new F3mDailyFeed(T){Bootstrap=new(T,initialGate.Export())};
        original.Ingest(T.AddHours(12),110,101,T.AddHours(12).AddMinutes(1));
        var restored=F3mDailyFeed.ImportCheckpoint(Round(original.ExportCheckpoint()));
        Check(Json(original.ExportCheckpoint())==Json(restored.ExportCheckpoint()),"daily-partial-day-round-trip");
        Check(restored.Bars.Count==0&&restored.Watermark==T.AddHours(12).AddMinutes(1),"no-premature-closed-day");
        foreach(var f in new[]{original,restored}){
            f.Ingest(T.AddHours(23).AddMinutes(59),115,103,T.AddDays(1));
            f.Advance(T.AddDays(3));
            f.Ingest(T.AddDays(3),117,114,T.AddDays(3).AddMinutes(1));
            f.Advance(T.AddDays(4));
        }
        Check(Json(original.ExportCheckpoint())==Json(restored.ExportCheckpoint()),"daily-suffix-exact");
        Check(restored.Bars.Count==2&&restored.Bars[0].High==115&&restored.Bars[1].DayUtc==T.AddDays(3),"daily-gaps-not-fabricated");
        var c=restored.ExportCheckpoint();
        Reject(()=>F3mDailyFeed.ImportCheckpoint(c with{Watermark=T}),"daily-watermark-tamper");
        Reject(()=>F3mDailyFeed.ImportCheckpoint(c with{Rows=c.Rows.Reverse().ToArray()}),"daily-order-tamper");
        Reject(()=>restored.Ingest(T.AddDays(3),120,115,T.AddDays(4)),"daily-late-minute-after-restore");
        var empty=new F3mDailyFeed(T);
        Check(Json(empty.ExportCheckpoint())==Json(F3mDailyFeed.ImportCheckpoint(Round(empty.ExportCheckpoint())).ExportCheckpoint()),"daily-empty");
    }

    private static void Evidence()
    {
        var cohorts=new[]{(T.AddYears(-1),100),(T,100),(T,500),(T,2500),(T.AddYears(1),100)};
        var original=new F3mWalletEvidence(T,cohorts);
        void Day(F3mWalletEvidence o,int d)
        {
            var at=T.AddDays(d).AddMinutes(-1);
            foreach(var mode in F3mShadowBook.Modes)
            foreach(int cost in new[]{1,2})
                o.Receive(mode,100,cost)(at,"cash",100+(mode=="M"?d*(cost==1?.8:.6):mode=="X"?d*.2:0));
            o.Certify(T.AddDays(d));
        }
        // Baseline has no fabricated trade; cash evidence is synthetic here.
        for(int d=1;d<=40;d++)Day(original,d);
        var boundary=T.AddDays(40);
        var at=boundary;
        original.Receive("M",100,1)(at,"cash",131);
        original.Receive("M",100,1)(at,"cash",132);
        original.Receive("M",100,1)(at,"entry",0);
        original.Receive("M",100,1)(at.AddSeconds(1),"equity",130);
        original.Receive("M",100,1)(at.AddDays(1).AddSeconds(1),"close",0);
        original.Receive("M",100,1)(at.AddDays(1).AddSeconds(1),"cash",128);
        var snap=original.ExportCheckpoint();
        var restored=F3mWalletEvidence.ImportCheckpoint(Round(snap));
        Check(Json(snap)==Json(restored.ExportCheckpoint()),"evidence-all-cohorts-pending-round-trip");
        Check(restored.ExportCheckpoint().Pending.Length==6,"same-boundary-future-receipts-not-published");
        foreach(var o in new[]{original,restored}){
            o.Certify(at.AddSeconds(2)); // includes entry and fresh equity, not future close
            o.Certify(at.AddDays(1)); // stale equity at day boundary => no fresh mark
            o.Certify(at.AddDays(1).AddSeconds(2));
            for(int d=42;d<=60;d++)Day(o,d);
        }
        var result=restored.ExportCheckpoint();
        Check(Json(original.ExportCheckpoint())==Json(result),"evidence-exact-suffix");
        var a=result.Books.Single(b=>b.Birth==T&&b.Capital==100).Arms.Single(a=>a.Key=="M/1");
        Check(a.Open==0&&a.Rejected>0&&a.Marks.All(m=>m.At<=result.Certified),"stale-open-mark-rejected-and-close-recovered");
        Check(result.Books.Single(b=>b.Birth>T).Events==0,"future-cohort-remains-unobserved");
        // Compare a fresh selector evaluation from identical evidence. This is
        // not preservation of an existing selector's own mutable state.
        string Decision(F3mWalletEvidence evidence)
        {
            var scope=new NativeArmContext("fixture",new Dictionary<string,string?>{
                ["RESEARCH_CP220F4_PAIRWISE"]="1",["RESEARCH_CP220F4_COHORT"]="1",["RESEARCH_CP220F_MATCH_ALL"]="1"
            });
            string audit="";
            scope.Run(()=>{
                var selector=evidence.NewMedium();
                selector.Advance(result.Certified,100,true,true);
                audit=Json(selector.Audit());
            });
            return audit;
        }
        Check(Decision(original)==Decision(restored),"fresh-selector-evidence-equivalence");
        Reject(()=>F3mWalletEvidence.ImportCheckpoint(snap with{Sequence=snap.Sequence+1}),"evidence-count-tamper");
        Reject(()=>F3mWalletEvidence.ImportCheckpoint(snap with{Pending=snap.Pending.Skip(1).ToArray()}),"evidence-missing-pending");
        Reject(()=>F3mWalletEvidence.ImportCheckpoint(snap with{Pending=snap.Pending.Append(snap.Pending[0]).ToArray()}),"evidence-duplicate-sequence");
        Reject(()=>restored.Receive("M",100,1)(T,"cash",1),"evidence-rejects-late-receipt-after-restore");
        var book=result.Books.Single(b=>b.Birth==T&&b.Capital==100);
        var arms=book.Arms.ToArray();arms[0]=arms[0] with{Marks=arms[0].Marks.Skip(1).ToArray()};
        Reject(()=>F3mShadowBook.ImportCheckpoint(book with{Arms=arms}),"book-missing-mark-detected");
    }

    public static void Main()
    {
        Daily();Evidence();
        Console.WriteLine($"F3M_EVIDENCE_FIXTURE_RESULT passed={passed} nativeWalletStateSerialized=false selectorStateSerialized=false actualCloudRecoveryTested=false liveQualified=false");
    }
}
