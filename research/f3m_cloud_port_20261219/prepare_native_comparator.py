#!/usr/bin/env python3
"""Generate a broker-disconnected comparator from the pinned token-free V108 ZIP.
Only the frozen native source, profiles and the pure recovery/adapter functions
are compiled; the SDK robot, bridge, credentials and network clients are not.
"""
import argparse, hashlib, pathlib, zipfile
EXPECTED_SHA="5543563626f327a45ed8dd2ad7d0befd3333cedb89631e467e7da7143c6352e6"
TOP=("BrokerNativeEngine.cs","NativeBootstrapFactory.cs","NativeRecoveryBootstrap.cs",
     "RecoveryCohortPlan.cs","PackedRows.cs","LosslessRowCodec.cs","ObservedLatency.cs",
     "FundingLifecycle.cs","BrokerQuoteAdmission.cs","HistoricalMetadata.cs",
     "RecoveryFingerprint.cs","CausalSnapshotJson.cs","EquityDrawdownTracker.cs",
     "CausalQuoteIngress.cs")

ADAPTER=r'''
using System.Globalization;
using System.Text.Json;
using System.Collections.Concurrent;
using V=Rizan.Virtual.API;
using X=Rizan.Portfolio.Xau;
namespace Rizan.CTrader;

internal enum OrderSwitch { No,Yes }
internal sealed class CompareStop : Exception
{
    internal string Code {get;}
    internal CompareStop(string code):base(code){Code=code;}
}
internal sealed class IntentMatcher
{
    private readonly Queue<(string Claim,BrokerResult Result)> receipts=new();
    internal long Expected,ExpectedOpen,Matched,MatchedOpen,SuccessfulOpen,FailedOpen;
    internal readonly Dictionary<string,long> Failures=new();
    internal string? FirstError {get;private set;}
    internal string? IntentSymbol {get;private set;}
    internal string? IntentKind {get;private set;}
    internal int Remaining=>receipts.Count;
    internal void Fail(string reason){FirstError??=reason;throw new CompareStop(reason);}
    internal void Prepare(IReadOnlyList<string> claims,IReadOnlyList<BrokerResult> results)
    {
        if(receipts.Count!=0)Fail("UNCONSUMED_PREVIOUS_RECEIPTS");
        if(claims.Count!=results.Count)Fail("CLAIM_RESULT_COUNT_UNCERTAIN");
        for(int i=0;i<claims.Count;i++)
        {
            if(string.IsNullOrEmpty(claims[i])||claims[i]!=results[i].Request)
                Fail("CLAIM_RESULT_IDENTITY_MISMATCH");
            receipts.Enqueue((claims[i],results[i]));
        }
    }
    internal BrokerResult Match(string request)
    {
        Expected++;var parts=request.Split('|');
        IntentKind=parts[0];
        IntentSymbol=parts.Length>2&&new[]{"EURUSD","XAUUSD","BTCUSD"}.Contains(parts[2])?parts[2]:null;
        bool opening=IntentKind=="OPEN";if(opening)ExpectedOpen++;
        if(receipts.Count==0)Fail("NATIVE_INTENT_WITHOUT_ACTUAL_CLAIM");
        var pair=receipts.Peek();
        if(pair.Claim!=request)Fail("NATIVE_ACTUAL_REQUEST_MISMATCH");
        receipts.Dequeue();Matched++;
        if(opening)
        {
            MatchedOpen++;
            if(pair.Result.Success)SuccessfulOpen++;
            else {
                FailedOpen++;
                var known=new[]{"ORDER_NOT_AUTHORIZED","BROKER_QUOTE_INVALID_OR_STALE",
                    "BROKER_VOLUME_OR_PROTECTION_INVALID","BROKER_MARGIN_OVER_50_PERCENT",
                    "POSITION_NOT_FOUND"};
                var reason=known.Contains(pair.Result.Error)?pair.Result.Error:"OTHER_BROKER_OR_EXECUTION_FAILURE";
                Failures[reason]=Failures.GetValueOrDefault(reason)+1;
            }
        }
        return pair.Result;
    }
    internal void Complete()
    {
        if(FirstError!=null)throw new CompareStop(FirstError);
        if(receipts.Count!=0)Fail("ACTUAL_CLAIM_WITHOUT_NATIVE_INTENT");
    }
}
internal sealed record RecordAt(long Sequence,string Kind,JsonElement Data);
internal sealed class OfflineCompare : IDisposable
{
    private readonly string[] canonical={"EURUSD","XAUUSD","BTCUSD"};
    private readonly OrderSwitch Order=OrderSwitch.Yes; // replay only, no SDK.
    private BrokerContract[] contracts=Array.Empty<BrokerContract>();
    private double leverage;
    private DateTime birth,logical;
    private bool opened,foreign;
    private bool[] openSymbols=new bool[3];
    private Row?[] observedBars=new Row?[3];
    private NativeBootstrapFactory? bootstrap;
    private BrokerNativeEngine? engine;
    private BrokerNativeSignals? signals;
    private F3mDailyFeed? daily;
    private FundingLifecycle? funding;
    private BrokerState? cached;
    private readonly ConcurrentDictionary<long,byte> knownFunding=new();
    private readonly ConcurrentDictionary<long,byte> deliveredClosed=new();
    private readonly HashSet<long> booked=new();
    private readonly Queue<PaperReceipt> replayPaper=new();
    private readonly IntentMatcher matcher=new();
    private readonly Dictionary<string,long> eventCounts=new();
    private long actualClaims,actualResults,completedThrough,currentEvent;
    private DateTime? lastObserved;
    private bool ready;
    private int bootstrapChunks;
    private string? terminalStatus;
    private string? exceptionType;
    private static DateTime Floor(DateTime value)=>value.AddTicks(-(value.Ticks%TimeSpan.TicksPerMinute));

    private static IEnumerable<RecordAt> ReadRows(TextReader input)
    {
        long last=0;
        for(string? line;(line=input.ReadLine())!=null;)
        {
            if(string.IsNullOrWhiteSpace(line))throw new CompareStop("EMPTY_EXPORT_LINE");
            using var doc=JsonDocument.Parse(line);
            var root=doc.RootElement;
            long seq=root.GetProperty("Sequence").GetInt64();
            if(seq!=last+1)throw new CompareStop("JOURNAL_SEQUENCE_DISCONTINUITY");
            last=seq;
            yield return new RecordAt(seq,root.GetProperty("Kind").GetString()!,root.GetProperty("Data").Clone());
        }
    }
    private void StartHeader(JournalHeader header)
    {
        if(ready)throw new CompareStop("NEW_HEADER_AFTER_READY");
        // Approved V106 journal identity is retained by V108 recovery.
        if(header.Version!=4||header.Key!="F3M106"||header.Order!="Yes"||
            !header.Symbols.SequenceEqual(canonical)||
            header.Build!=QuoteGuardJournalCompatibility.ApprovedV106Build)
            throw new CompareStop("JOURNAL_HEADER_OR_APPROVED_BUILD_MISMATCH");
        if(header.Contracts.Length!=3||header.Contracts.Any(c=>c.Leverage<=0))
            throw new CompareStop("BROKER_CONTRACT_MISSING");
        contracts=header.Contracts;leverage=contracts[0].Leverage;
        if(contracts.Any(c=>c.Leverage!=leverage))
            throw new CompareStop("ACCOUNT_LEVERAGE_INCONSISTENT");
        birth=header.Birth;bootstrap?.Dispose();bootstrap=new(birth);
    }
    internal object Run(TextReader input)
    {
        try
        {
            using var records=ReadRows(input).GetEnumerator();
            if(!records.MoveNext()||records.Current.Kind!="Header")
                throw new CompareStop("JOURNAL_HEADER_MISSING");
            JournalHeader header=records.Current.Data.Deserialize<JournalHeader>()!;
            StartHeader(header);
            var prices=new[]{new PackedRows(),new PackedRows(),new PackedRows()};
            bool has=records.MoveNext();
            while(has)
            {
                var row=records.Current;
                if(row.Kind=="Header"){
                    header=row.Data.Deserialize<JournalHeader>()!;StartHeader(header);
                    prices=new[]{new PackedRows(),new PackedRows(),new PackedRows()};
                    bootstrapChunks=0;has=records.MoveNext();continue;
                }
                if(row.Kind=="Warm"&&!ready){has=records.MoveNext();continue;}
                if(row.Kind=="Bootstrap"&&!ready){
                    var chunk=row.Data.Deserialize<BootstrapChunk>()!;
                    prices[chunk.Symbol].AddNative(chunk.Gzip,chunk.Unpack());
                    bootstrapChunks++;has=records.MoveNext();continue;
                }
                if(row.Kind=="Ready"&&!ready){
                    var at=row.Data.Deserialize<BootstrapReady>()!.Certified;
                    bootstrap!.Supply(prices[0],prices[1],prices[2],at);
                    prices=new[]{new PackedRows(),new PackedRows(),new PackedRows()};
                    bootstrap.Replay();bootstrap.Complete();daily=bootstrap.Daily;signals=bootstrap.Signals;
                    logical=at;InstallFundingBaseline(header.Funding??throw new CompareStop("FUNDING_BASELINE_MISSING"));
                    CreateEngine(header.InitialBalance);ready=true;
                    completedThrough=row.Sequence;has=records.MoveNext();continue;
                }
                if(!ready||row.Kind!="Event")throw new CompareStop("JOURNAL_UNEXPECTED_RECORD");
                currentEvent=row.Sequence;
                var item=row.Data.Deserialize<MarketEvent>()!;
                lastObserved=item.Observed;
                var claims=new List<string>();var results=new List<BrokerResult>();
                long lastGroupSequence=row.Sequence;
                has=records.MoveNext();
                while(has&&records.Current.Kind!="Event"){
                    var receipt=records.Current;lastGroupSequence=receipt.Sequence;
                    if(receipt.Kind=="Claim")claims.Add(receipt.Data.GetProperty("Request").GetString()!);
                    else if(receipt.Kind=="Result")results.Add(receipt.Data.Deserialize<BrokerResult>()!);
                    else if(receipt.Kind=="PaperReceipt")replayPaper.Enqueue(receipt.Data.Deserialize<PaperReceipt>()!);
                    else throw new CompareStop("JOURNAL_TRANSACTION_FORMAT");
                    has=records.MoveNext();
                }
                // The captured head can be in the middle of an in-flight group.
                // Only a following Event certifies this group's boundary.
                if(!has){terminalStatus="LATEST_GROUP_EXCLUDED";break;}
                actualClaims+=claims.Count;actualResults+=results.Count;
                matcher.Prepare(claims,results);
                Apply(item);
                matcher.Complete();
                if(replayPaper.Count!=0)throw new CompareStop("JOURNAL_UNUSED_PAPER_RECEIPT");
                eventCounts[item.Kind]=eventCounts.GetValueOrDefault(item.Kind)+1;
                completedThrough=lastGroupSequence;
            }
            terminalStatus=ready&&eventCounts.Values.Sum()>0?
                "MATCHED_COMPLETE_ADMITTED_PREFIX":"NO_COMPLETE_MARKET_PREFIX";
        }
        catch(CompareStop e){terminalStatus=e.Code;}
        catch(Exception e){terminalStatus=matcher.FirstError??"NATIVE_REPLAY_OR_INPUT_FAILURE";exceptionType=e.GetType().Name;}
        return new{
            version="V108_READONLY_NATIVE_COMPARATOR_V1",terminalStatus,exceptionType,ready,bootstrapChunks,
            completedThrough,currentEvent,lastObserved,eventCounts,
            shadowWallets=engine?.ActiveShadowWallets,donor=engine?.Mode,
            brokerBalance=cached?.Balance,brokerEquity=cached?.Equity,brokerMargin=cached?.Margin,
            brokerPositions=cached?.Positions.Length,primaryFunded=engine?.PrimaryFunded,
            nativeIntents=matcher.Expected,nativeOpenIntents=matcher.ExpectedOpen,
            actualClaims,actualResults,matchedIntents=matcher.Matched,matchedOpenIntents=matcher.MatchedOpen,
            successfulOpen=matcher.SuccessfulOpen,failedOpen=matcher.FailedOpen,blockingCategories=matcher.Failures,
            intentKind=matcher.IntentKind,intentSymbol=matcher.IntentSymbol,
            inputScope="admitted_journal_only_complete_event_groups",
            actualQuoteMarginEligibilityForUnclaimedIntentVerified=false,
            rawMarketGapRecoveryVerified=false,brokerOrdersSent=0
        };
    }
    private PaperMarketFrame[] PaperFill(string wallet,DateTime after,DateTime due)
    {
        var frames=new List<PaperMarketFrame>();int part=0;
        while(true){
            if(replayPaper.Count==0)throw new CompareStop("PAPER_RECEIPT_MISSING");
            var r=replayPaper.Dequeue();
            if(r.Wallet!=wallet||r.Due!=due||r.Part!=part++)throw new CompareStop("PAPER_RECEIPT_IDENTITY");
            frames.AddRange(r.Frames);if(r.Last)return frames.ToArray();
        }
    }
    private V.TradeResult BrokerOpen(Host host,V.TradeType side,string symbol,double volume,string label,double sl,double tp,string comment)
        =>Transaction(host,FormattableString.Invariant($"OPEN|{side}|{symbol}|{volume:R}|{label}|{sl:R}|{tp:R}"));
    private V.TradeResult BrokerModify(Host host,V.Position position,double sl,double tp)
        =>Transaction(host,FormattableString.Invariant($"MODIFY|{position.Id}|{sl:R}|{tp:R}"));
    private V.TradeResult BrokerClose(Host host,V.Position position)
        =>Transaction(host,"CLOSE|"+position.Id.ToString(CultureInfo.InvariantCulture));
    private V.TradeResult Transaction(Host host,string request)
    {
        var result=matcher.Match(request);
        cached=result.State;foreign=cached.Foreign;ApplyFunding(cached,true);Sync(host,cached);
        engine!.BrokerReceipt(cached.Observed,cached.Quotes);
        if(result.Position!=null&&result.Success&&!request.StartsWith("MODIFY|",StringComparison.Ordinal))
            host.OnFillEvidence?.Invoke(host.Server.TimeInUtc,request.StartsWith("OPEN|",StringComparison.Ordinal)?"entry":"close");
        return new(){IsSuccessful=result.Success,Position=result.Position,Error=result.Error};
    }
    public void Dispose()=>bootstrap?.Dispose();
    // Exact pure adapter methods recovered from the pinned V108 source.
__ADAPTER_METHODS__
}
__RECORD_TYPES__

internal static class AuditProgram
{
    static void Check(bool value){if(!value)throw new InvalidOperationException("COMPARATOR_SELFTEST_FAIL");}
    static void Expect(string reason,Action action)
    {
        try{action();}catch(CompareStop e){Check(e.Code==reason);return;}
        throw new InvalidOperationException("EXPECTED_COMPARATOR_DIVERGENCE_MISSING");
    }
    static object SelfTest()
    {
        string request="OPEN|Buy|EURUSD|1000|SYNTHETIC|5|6";
        var success=new BrokerResult(true,null,"",null!,request);
        var denied=new BrokerResult(false,null,"BROKER_MARGIN_OVER_50_PERCENT",null!,request);
        var m=new IntentMatcher();m.Prepare(new[]{request},new[]{success});Check(m.Match(request).Success);m.Complete();
        Check(m.ExpectedOpen==1&&m.MatchedOpen==1&&m.SuccessfulOpen==1);
        m=new();m.Prepare(new[]{request},new[]{denied});Check(!m.Match(request).Success);m.Complete();
        Check(m.FailedOpen==1&&m.Failures["BROKER_MARGIN_OVER_50_PERCENT"]==1);
        m=new();m.Prepare(Array.Empty<string>(),Array.Empty<BrokerResult>());
        Expect("NATIVE_INTENT_WITHOUT_ACTUAL_CLAIM",()=>m.Match(request));
        m=new();m.Prepare(new[]{request},new[]{success});
        Expect("NATIVE_ACTUAL_REQUEST_MISMATCH",()=>m.Match("OPEN|Buy|BTCUSD|1|EXAMPLE|5|6"));
        m=new();m.Prepare(new[]{request},new[]{success});Expect("ACTUAL_CLAIM_WITHOUT_NATIVE_INTENT",m.Complete);
        m=new();Expect("CLAIM_RESULT_COUNT_UNCERTAIN",()=>m.Prepare(new[]{request},Array.Empty<BrokerResult>()));
        m=new();Expect("CLAIM_RESULT_IDENTITY_MISMATCH",()=>m.Prepare(new[]{"OTHER"},new[]{success}));
        _=BrokerProfiles.Read("MediumProfile");
        using var boot=new NativeBootstrapFactory(new DateTime(2026,12,20,0,0,0,DateTimeKind.Utc));
        using var cmp=new OfflineCompare();
        // Synthetic discontinuous journal must fail before any native replay.
        var discontinuous=JsonSerializer.SerializeToElement(cmp.Run(new StringReader("{\"Sequence\":2,\"Kind\":\"Header\",\"Data\":{}}\n")));
        Check(discontinuous.GetProperty("terminalStatus").GetString()=="JOURNAL_SEQUENCE_DISCONTINUITY");
        return new{status="SYNTHETIC_MATCHER_AND_FROZEN_RESOURCE_PASS",fixtures=9,
            realJournalRead=false,realOrders=0,liveParityVerified=false};
    }
    public static int Main(string[] args)
    {
        var output=Console.Out;var error=Console.Error;
        // No raw native logs/identifiers are allowed into CI output.
        Console.SetOut(TextWriter.Null);Console.SetError(TextWriter.Null);
        try{
            object result;
            if(args.Length==1&&args[0]=="--self-test")result=SelfTest();
            else if(args.Length==1&&args[0]=="--stdin"){
                using var cmp=new OfflineCompare();result=cmp.Run(Console.In);
            }else throw new ArgumentException("SELF_TEST_OR_STDIN_ONLY");
            output.WriteLine("F3M_COMPARATOR_RESULT "+JsonSerializer.Serialize(result));return 0;
        }catch(Exception e){
            output.WriteLine("F3M_COMPARATOR_RESULT "+JsonSerializer.Serialize(new{status="COMPARATOR_UNVERIFIED",errorType=e.GetType().Name,brokerOrdersSent=0}));return 1;
        }finally{Console.SetOut(output);Console.SetError(error);}
    }
}
'''

def part(text,start,end):
    a=text.index(start);b=text.index(end,a+len(start))
    return text[a:b].rstrip()+"\n"

def main():
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=pathlib.Path);p.add_argument("output",type=pathlib.Path)
    a=p.parse_args()
    if hashlib.sha256(a.archive.read_bytes()).hexdigest()!=EXPECTED_SHA:
        raise SystemExit("FROZEN_SOURCE_SHA256_MISMATCH")
    a.output.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(a.archive) as z:
        root="RizanF3Medium/"
        robot=z.read(root+"RizanF3MediumRobot.cs").decode("utf-8-sig")
        allowed=set(TOP)
        for name in z.namelist():
            if not name.startswith(root):continue
            rel=name[len(root):];path=pathlib.PurePosixPath(rel)
            if not rel or name.endswith("/") or path.is_absolute() or ".." in path.parts:continue
            if rel in allowed or (path.parts[0] in ("source","native_replay") and path.suffix==".cs") or (path.parts[0]=="profiles" and path.suffix==".json"):
                target=a.output/path
                target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(name))
    methods="".join([
        part(robot,"    private void CreateEngine(","    private void Warm("),
        part(robot,"    private void Source(Action","    private MarketObservation ObserveMarket("),
        part(robot,"    private void Apply(MarketEvent","    private int RollAt("),
        part(robot,"    private static bool ExternalAllowed(","    private ExternalCashFlow[] ReadExternalCashFlows("),
        part(robot,"    private void InstallFundingBaseline(","    private BrokerState Capture("),
        part(robot,"    private void Sync(Host","    private V.TradeResult BrokerOpen("),
    ])
    records=part(robot,"internal sealed record MarketFrame(","internal sealed class BrokerJournal")+part(robot,"internal sealed record BootstrapReady(","internal sealed record StartupProgress(")
    (a.output/"AuditProgram.cs").write_text(ADAPTER.replace("__ADAPTER_METHODS__",methods).replace("__RECORD_TYPES__",records))
    files="".join(f'<Compile Include="{name}" />' for name in TOP)
    (a.output/"Comparator.csproj").write_text(f'''<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>
<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType><LangVersion>latest</LangVersion>
<Nullable>enable</Nullable><ImplicitUsings>enable</ImplicitUsings><DefineConstants>REPLAY</DefineConstants>
<EnableDefaultCompileItems>false</EnableDefaultCompileItems><AssemblyName>F3MReadOnlyComparator</AssemblyName>
<StartupObject>Rizan.CTrader.AuditProgram</StartupObject><Deterministic>true</Deterministic>
</PropertyGroup><ItemGroup><Compile Include="AuditProgram.cs"/><Compile Include="source/**/*.cs"/>
<Compile Include="native_replay/**/*.cs"/>{files}
<EmbeddedResource Include="profiles/*.json" LogicalName="RizanF3Medium.profiles.%(Filename)%(Extension)"/>
</ItemGroup></Project>''')
    print("F3M_COMPARATOR_SOURCE_SHA256_VERIFIED")
if __name__=="__main__":main()
