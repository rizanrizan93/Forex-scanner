# F3 Medium RC1 isolated repair checkpoint — 26 Dec 2026 WIB

Status: candidate only, NOT qualified for replacement of LIVE instance. No broker connection, order, VPS mutation, frozen/main change or journal rewrite.

Base exact: GitHub Actions artifact 17514803916 / run 50983614311; artifact ZIP SHA256 ef6bef3e4e3132fb2ba24ef4639dfd47ecd7f6c1769dc23cdb1617085111340c; inner F3M_V109_RC1_SOURCE.zip SHA256 bf3dd5a7a1aeea582fdaa123467223da6f420ee08df809ab4f93cf13c0298121. Artifact expires 5 Jan 2027 12:45 WIB. Build against cTrader.Automate 1.0.21; bridge files obtained from commit 291d04fc21d19bc1af6d5ab647672f10ae113611 (PortfolioBridgeClient 25c17e05bdb7bf031869a8468eedce07cc9e959f; PortfolioRecoveryConnection 8679a89faa57d67fa76682e79229de3c7626d7cd; DurableReplayJournal 2e8f0e908b662647d1ed03706d8d0482476936f3).

## Results
- SDK port build succeeded. Existing full port test suite: **38/38 groups PASS**.
- New disconnected C# test executable: **30/30 groups PASS**. Ten cursor length cases including 244 and 245 minutes; synthetic interruption at 97/244; double increment fail-closed. New cursor checks actual synchronous Record/Apply contract, not actual broker minute restoration.
- Native seed entry primary + six shadow order-requesting wallets (both 1x/2x cost) exercised five guarded quote fixtures. Fresh and exactly 10s old allowed on guard, ordinary margin/protection may still reject a valid-price order. At 11s, 29s and missing symbol: no primary/shadow fills. Validity fixtures reject future, crossed, and nonfinite target quotes; final receipt frame does not fall back to old marks. Serialized receipt round-trip included. Legacy version 0 missing/stale fills reproduced deliberately to retain old stored state; no retroactive reconstruction. Mixed receipt versions rejected. Receipt before due faults.
- Native existing wallet/selector/seed/evidence fixtures still pass; this is not historical 1x/2x financial/MC parity or proof of no missed live order.
- Actual audit run 51861329890 observation succeeded 26 Dec 06:02 WIB (sequence ~1,711,041); comparator failed export safety cap 1,000,000. Last successful admitted-prefix native compare 775,795 on 22 Dec; not proof of raw feed completeness. No confirmed missed execution.

## Outstanding gates (do not deploy)
1. Retain exact old journal prefix and restore it with legacy paper receipt behavior; original schema-4 header build identity must remain allowlisted, not bypassed. Old Gap skips were never logged: do not insert historical orders or mutate journal. Assess missing raw market minutes separately. Test uninterrupted/restored state equivalence on authorized read-only original Yes-stream at complete groups, then introduce V1 receipts on disconnected continuation; compare state/evidence/selector/funding/requests. No legacy rewriting. Existing exporter strips new QuoteGuardVersion; preserve it when adapting comparator. Unknown versions must fail closed. Existing position marking/stop simulation is not changed by this entry-only candidate.
2. Fix capacity by bounded paged export of pinned prefix, not removing guards: maintain source low priority, RAM floor, indexed batches, per-page time/row caps, immutable target head and identity, contiguous sequence and matching hash across chunks, ephemeral isolated runner only, no raw uploads. Reconstitute once before native compare, excluding unfinished tail group. Need actual source host runtime qualification before scheduling. Read-only audit workflow permission distinct from production mutation; no change to cBot or bridge service.
3. Verify per-symbol real feed coverage and broker session flags; holiday/weekend alone does not prove closure for BTC. Investigate restart cause from original logs, not screenshots of progress. Native price guard/risk regression on exact historical controls, both fees and MC, then user decision on replacement.

## Reproduce
Extract exact inner source archive; from directory containing RizanF3Medium apply patch below (strip 1). Build existing port-tests using matching bridge files; isolated tests use included csproj and RepairTests.cs. SDK 8.0.419, target net8.0 isolated; cTrader target net6.0. No credentials or private journal required for synthetic fixtures.

### Source diff
```diff
--- a/RizanF3Medium/BrokerQuoteAdmission.cs
+++ b/RizanF3Medium/BrokerQuoteAdmission.cs
@@ -4,6 +4,7 @@
 internal enum QuoteRejection { None, NonFinitePrice, NonPositivePrice, CrossedQuote, NonUtcClock, FutureTimestamp, StaleTimestamp, OutsideCurrentMinute }
 internal static class BrokerQuoteAdmission
 {
+    internal const int OrderMaxAgeSeconds=10;
     internal static QuoteRejection Check(DateTime tickAt,DateTime observed,double bid,double ask,int maxAgeSeconds=-1,bool requireCurrentMinute=false)
     {
         if(!double.IsFinite(bid)||!double.IsFinite(ask))return QuoteRejection.NonFinitePrice;
--- a/RizanF3Medium/ObservedLatency.cs
+++ b/RizanF3Medium/ObservedLatency.cs
@@ -1,7 +1,29 @@
 using System.Collections.Concurrent;
 namespace Rizan.CTrader;
 internal sealed record BrokerQuote(string Symbol,DateTime At,double Bid,double Ask);
-internal sealed record PaperMarketFrame(DateTime Observed,BrokerQuote[] Quotes);
+internal sealed record PaperMarketFrame(DateTime Observed,BrokerQuote[] Quotes,int QuoteGuardVersion=0);
+// Version 0 is legacy journal evidence; version 1 admits only the target quote
+// actually present in the final receipt frame and at most ten seconds old.
+internal static class PaperQuoteGuard
+{
+    internal const int CurrentVersion=1;
+    internal static int Version(PaperMarketFrame[] path)
+    {
+        if(path.Length==0)throw new InvalidDataException("PAPER_RECEIPT_EMPTY");
+        int version=path[0].QuoteGuardVersion;
+        if(path.Any(f=>f.QuoteGuardVersion!=version)||version<0||version>CurrentVersion)
+            throw new InvalidDataException("PAPER_QUOTE_GUARD_VERSION");
+        return version;
+    }
+    internal static bool Admits(PaperMarketFrame[] path,string symbol,DateTime clock)
+    {
+        if(Version(path)==0)return true;
+        var last=path[^1];
+        if(last.Observed!=clock)throw new InvalidDataException("PAPER_QUOTE_GUARD_CLOCK");
+        var matches=last.Quotes.Where(q=>q.Symbol==symbol).ToArray();
+        return matches.Length==1&&BrokerQuoteAdmission.Check(matches[0].At,clock,matches[0].Bid,matches[0].Ask,BrokerQuoteAdmission.OrderMaxAgeSeconds)==QuoteRejection.None;
+    }
+}
 internal sealed record PaperReceipt(string Wallet,DateTime Due,int Part,bool Last,PaperMarketFrame[] Frames);
 // Main-thread observations continue while the serialized native worker awaits an
 // actual past quote. The first wallet waits; peers consume the same observed path.
--- a/RizanF3Medium/native_replay/ApiStubs.cs
+++ b/RizanF3Medium/native_replay/ApiStubs.cs
@@ -24,7 +24,7 @@
  void IndexHistory(){while(indexedHistory<History.Count){var h=History[indexedHistory++];var key=(h.SymbolName,h.Label);if(!historyLabels.TryGetValue(key,out var l))historyLabels[key]=l=new();l.Add(h);int first=h.Label.IndexOf('|'),second=first<0?-1:h.Label.IndexOf('|',first+1);if(second>=0){key=(h.SymbolName,h.Label.Substring(0,second+1));if(!historyBaskets.TryGetValue(key,out l))historyBaskets[key]=l=new();l.Add(h);}}}
  public IEnumerable<HistoricalTrade> HistoryForLabel(string symbol,string label){IndexHistory();return historyLabels.TryGetValue((symbol,label),out var l)?l:Array.Empty<HistoricalTrade>();}
  public IEnumerable<HistoricalTrade> HistoryForBasket(string symbol,string prefix){IndexHistory();return historyBaskets.TryGetValue((symbol,prefix),out var l)?l:Array.Empty<HistoricalTrade>();}
- public IAccount Account{get;}=new();public SymbolsCollection Symbols{get;}=new();public Symbol Symbol=>Symbols.GetSymbol(SymbolName);public string SymbolName{get;set;}="XAUUSD";public List<Position> Positions{get;}=new();public List<HistoricalTrade> History{get;}=new();public List<object> PendingOrders{get;}=new();public IServer Server{get;}=new();public LocalStorage LocalStorage{get;}=new();public TimerObject Timer{get;}=new();public MarketData MarketData{get;}=new();public Action? BeforeMarketFill;
+ public IAccount Account{get;}=new();public SymbolsCollection Symbols{get;}=new();public Symbol Symbol=>Symbols.GetSymbol(SymbolName);public string SymbolName{get;set;}="XAUUSD";public List<Position> Positions{get;}=new();public List<HistoricalTrade> History{get;}=new();public List<object> PendingOrders{get;}=new();public IServer Server{get;}=new();public LocalStorage LocalStorage{get;}=new();public TimerObject Timer{get;}=new();public MarketData MarketData{get;}=new();public Action? BeforeMarketFill;public Func<string,bool>? MarketFillAdmission;
  public Action? BrokerMark;
  public Func<TradeType,string,double,string,double,double,string,TradeResult>? BrokerOpen;
  public Func<Position,double,double,TradeResult>? BrokerModify;
@@ -32,7 +32,7 @@
  protected virtual void OnException(Exception exception){}protected virtual void OnStart(){}protected virtual void OnTick(){}protected virtual void OnTimer(){}protected virtual void OnStop(){}public void Stop(){}public void Print(string s,params object[] o){}public void BeginInvokeOnMainThread(Action a)=>a();
 
  protected TradeResult ExecuteMarketOrder(TradeType side,string symbol,double volume,string label,double sl,double tp,string comment){
-  Requests++;if(BrokerOpen!=null)return BrokerOpen(side,symbol,volume,label,sl,tp,comment);BeforeMarketFill?.Invoke();LastVolume=volume;var sym=Symbols.GetSymbol(symbol);double slip=(symbol=="BTCUSD"?sym.Bid*.0001:symbol=="XAUUSD"?.05:.00001)*FeeFactor,feeUnit=(symbol=="BTCUSD"?((side==TradeType.Buy?sym.Ask:sym.Bid)+ (side==TradeType.Buy?1:-1)*slip)*.0005:symbol=="XAUUSD"?.03:.00003)*FeeFactor;
+  Requests++;if(BrokerOpen!=null)return BrokerOpen(side,symbol,volume,label,sl,tp,comment);BeforeMarketFill?.Invoke();if(MarketFillAdmission!=null&&!MarketFillAdmission(symbol))return new(){IsSuccessful=false,Error="BROKER_QUOTE_INVALID_OR_STALE"};LastVolume=volume;var sym=Symbols.GetSymbol(symbol);double slip=(symbol=="BTCUSD"?sym.Bid*.0001:symbol=="XAUUSD"?.05:.00001)*FeeFactor,feeUnit=(symbol=="BTCUSD"?((side==TradeType.Buy?sym.Ask:sym.Bid)+ (side==TradeType.Buy?1:-1)*slip)*.0005:symbol=="XAUUSD"?.03:.00003)*FeeFactor;
   if(Reject)return new(){IsSuccessful=false};double quote=side==TradeType.Buy?sym.Ask:sym.Bid;int sign=side==TradeType.Buy?1:-1;double entry=quote+sign*slip;double actualVolume=volume*ReturnVolumeFactor;
   if(sym.GetEstimatedMargin(side,volume)+actualVolume*feeUnit>Account.FreeMargin)return new(){IsSuccessful=false,Error="BROKER_MARGIN"};
   var pos=new Position{EntryTime=Server.TimeInUtc,Id=Requests,SymbolName=symbol,Label=label,VolumeInUnits=actualVolume,TradeType=side,EntryPrice=entry,StopLoss=entry-sign*sl*sym.PipSize,TakeProfit=entry+sign*tp*sym.PipSize,Comment=comment,Commissions=-actualVolume*feeUnit};
--- a/RizanF3Medium/native_replay/Simulation.BrokerWallet.cs
+++ b/RizanF3Medium/native_replay/Simulation.BrokerWallet.cs
@@ -15,7 +15,7 @@
   brokerWallet=true;
   // A virtual fill observes current broker quotes. It cannot advance the clock or
   // sample a historical OHLC path during execution.
-  host.BeforeMarketFill=null;
+  host.BeforeMarketFill=null;host.MarketFillAdmission=null;
  }
 
  void RequireBrokerShadow(){
--- a/RizanF3Medium/native_replay/Simulation.ObservedReceipt.cs
+++ b/RizanF3Medium/native_replay/Simulation.ObservedReceipt.cs
@@ -13,8 +13,13 @@
         }
     }
     internal void InstallObservedLatency(string id,Func<string,DateTime,DateTime,PaperMarketFrame[]> receipt){
+        PaperMarketFrame[]? lastPath=null;
         host.BeforeMarketFill=()=>{
-            var path=receipt(id,_clock,_clock.AddSeconds(2));
+            lastPath=null;
+            var due=_clock.AddSeconds(2);
+            var path=receipt(id,_clock,due);
+            if(PaperQuoteGuard.Version(path)==PaperQuoteGuard.CurrentVersion&&path[^1].Observed<due)
+                throw new InvalidDataException("PAPER_RECEIPT_BEFORE_DUE");
             foreach(var frame in path){
                 ReceiveBrokerReceipt(frame.Observed,frame.Quotes);BrokerMarketEvents++;
                 host.Mark();
@@ -25,6 +30,8 @@
                 }
                 Observe();
             }
+            lastPath=path;
         };
+        host.MarketFillAdmission=symbol=>PaperQuoteGuard.Admits(lastPath??throw new InvalidDataException("PAPER_RECEIPT_MISSING"),symbol,_clock);
     }
 }
--- a/RizanF3Medium/NativeRecoveryBootstrap.cs
+++ b/RizanF3Medium/NativeRecoveryBootstrap.cs
@@ -123,7 +123,7 @@
     {
         if(lifecycle!=Lifecycle.Running||brokerWallet||_clock>boundary||_lastDataAt>=boundary)
             throw new InvalidOperationException("RECOVERY_FINANCIAL_CLOCK_CROSSES_PRIMARY_BIRTH");
-        brokerWallet=true;host.BeforeMarketFill=null;brokerCertified=boundary;
+        brokerWallet=true;host.BeforeMarketFill=null;host.MarketFillAdmission=null;brokerCertified=boundary;
         historicalCutoff=new DateTime(9998,12,31,0,0,0,DateTimeKind.Utc);
         seed.PromoteToBrokerSeeds();
     }
--- a/RizanF3Medium/RizanF3MediumRobot.cs
+++ b/RizanF3Medium/RizanF3MediumRobot.cs
@@ -368,7 +368,7 @@
             var frames=new List<PaperMarketFrame>();int part=0;
             while(true){if(replayPaper.Count==0)throw new InvalidDataException("PAPER_RECEIPT_MISSING");var r=replayPaper.Dequeue();if(r.Wallet!=wallet||r.Due!=due||r.Part!=part++)throw new InvalidDataException("PAPER_RECEIPT_IDENTITY");frames.AddRange(r.Frames);if(r.Last)return frames.ToArray();}
         }
-        var path=quoteTape.Until(after,due,worker!.Cancel);
+        var path=quoteTape.Until(after,due,worker!.Cancel).Select(f=>f with{QuoteGuardVersion=PaperQuoteGuard.CurrentVersion}).ToArray();
         for(int offset=0,part=0;offset<path.Length;offset+=128,part++)journal!.Write("PaperReceipt",new PaperReceipt(wallet,due,part,offset+128>=path.Length,path.Skip(offset).Take(128).ToArray()));
         return path;
     }
@@ -505,16 +505,15 @@
         }
         // Recover feature chronology only from the broker's completed bars. No
         // fabricated intraminute path or historical broker orders are generated.
-        while(!opened&&logical<Floor(now))
+        if(!opened)RecoveryMinuteCursor.Fill(ref logical,Floor(now),minute=>
         {
             var rows=new Row?[3];
             rows=main!.Invoke(()=>{
-                var result=new Row?[3];for(int sid=0;sid<3;sid++){int index=bars[sid].OpenTimes.GetIndexByExactTime(logical);if(index>=0)result[sid]=Bar(sid,index);}return result;
+                var result=new Row?[3];for(int sid=0;sid<3;sid++){int index=bars[sid].OpenTimes.GetIndexByExactTime(minute);if(index>=0)result[sid]=Bar(sid,index);}return result;
             });
             if(rows[1] is Row gold)rows[1]=gold with{Roll=RollAt(gold.At)};
-            Record(new("Gap",logical,now,Frame:new(logical,rows[0],rows[1],rows[2])));
-            logical=logical.AddMinutes(1);
-        }
+            Record(new("Gap",minute,now,Frame:new(minute,rows[0],rows[1],rows[2])));
+        });
         if(opened||logical!=Floor(now))return;
         var quotes=new Row?[3];bool any=false;
         for(int sid=0;sid<3;sid++)
@@ -708,7 +707,7 @@
             int sid=Array.IndexOf(canonical,symbol);var broker=symbols[sid];
             var direction=side==V.TradeType.Buy?TradeType.Buy:TradeType.Sell;
             var fresh=ticks[sid].LastTick;
-            var observed=Utc(Server.TimeInUtc);var reason=BrokerQuoteAdmission.Check(Utc(fresh.Time),observed,fresh.Bid,fresh.Ask,10);
+            var observed=Utc(Server.TimeInUtc);var reason=BrokerQuoteAdmission.Check(Utc(fresh.Time),observed,fresh.Bid,fresh.Ask,BrokerQuoteAdmission.OrderMaxAgeSeconds);
             if(reason!=QuoteRejection.None){quoteMetrics[sid].OrderRejected();Print("F3M_ORDER_QUOTE_REJECTED symbol={0} reason={1}; no order sent",canonical[sid],reason);return new(false,null,"BROKER_QUOTE_INVALID_OR_STALE",Capture());}
             double rounded=broker.NormalizeVolumeInUnits(volume,RoundingMode.Down);
             if(!double.IsFinite(volume)||volume<broker.VolumeInUnitsMin||volume>broker.VolumeInUnitsMax
--- /dev/null
+++ b/RizanF3Medium/RecoveryMinuteCursor.cs
@@ -0,0 +1,14 @@
+namespace Rizan.CTrader;
+internal static class RecoveryMinuteCursor
+{
+    internal static void Fill(ref DateTime logical,DateTime cutoff,Action<DateTime> record)
+    {
+        while(logical<cutoff)
+        {
+            var minute=logical;
+            record(minute);
+            if(logical!=minute.AddMinutes(1))
+                throw new InvalidDataException("RECOVERY_MINUTE_CURSOR_DIVERGENCE");
+        }
+    }
+}
```

### isolated/Isolated.csproj
```xml
<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>
<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType><LangVersion>latest</LangVersion>
<Nullable>enable</Nullable><ImplicitUsings>enable</ImplicitUsings><DefineConstants>REPLAY</DefineConstants>
<EnableDefaultCompileItems>false</EnableDefaultCompileItems><AssemblyName>F3MRepairTests</AssemblyName>
<StartupObject>RepairTests</StartupObject><Deterministic>true</Deterministic>
</PropertyGroup><ItemGroup>
<Compile Include="RepairTests.cs"/>
<Compile Include="../RizanF3Medium/source/**/*.cs"/>
<Compile Include="../RizanF3Medium/native_replay/**/*.cs"/>
<Compile Include="../RizanF3Medium/BrokerNativeEngine.cs;../RizanF3Medium/NativeBootstrapFactory.cs;../RizanF3Medium/NativeRecoveryBootstrap.cs;../RizanF3Medium/RecoveryCohortPlan.cs;../RizanF3Medium/PackedRows.cs;../RizanF3Medium/LosslessRowCodec.cs;../RizanF3Medium/ObservedLatency.cs;../RizanF3Medium/FundingLifecycle.cs;../RizanF3Medium/BrokerQuoteAdmission.cs;../RizanF3Medium/HistoricalMetadata.cs;../RizanF3Medium/RecoveryFingerprint.cs;../RizanF3Medium/CausalSnapshotJson.cs;../RizanF3Medium/EquityDrawdownTracker.cs;../RizanF3Medium/CausalQuoteIngress.cs;../RizanF3Medium/RecoveryMinuteCursor.cs"/>
<EmbeddedResource Include="../RizanF3Medium/profiles/*.json" LogicalName="RizanF3Medium.profiles.%(Filename)%(Extension)"/>
</ItemGroup></Project>

```

### isolated/RepairTests.cs
```csharp
using System.Text.Json;
using Rizan.CTrader;
using System.Reflection;

internal static class RepairTests
{
 static void Check(bool condition,string reason){if(!condition)throw new Exception(reason);}
 static int n;
 static void Test(string name,Action body){body();n++;Console.WriteLine($"PASS {name}");}
 static DateTime Start=new(2026,1,5,9,0,0,DateTimeKind.Utc);
 static void Main(){
  foreach(int count in new[]{0,1,2,3,4,5,60,243,244,245}){
   Test($"gap_{count}",()=>{
    DateTime clock=Start;var seen=new List<DateTime>();
    RecoveryMinuteCursor.Fill(ref clock,Start.AddMinutes(count),minute=>{seen.Add(minute);clock=minute.AddMinutes(1);});
    Check(clock==Start.AddMinutes(count)&&seen.SequenceEqual(Enumerable.Range(0,count).Select(i=>Start.AddMinutes(i))),"cursor missed/duplicated minute");
   });
  }
  Test("gap_resume_97_of_244",()=>{
   DateTime clock=Start;var seen=new List<DateTime>();void Apply(DateTime minute){seen.Add(minute);clock=minute.AddMinutes(1);}
   RecoveryMinuteCursor.Fill(ref clock,Start.AddMinutes(97),Apply);
   // Simulated process restore from last recorded Gap, with no new past order.
   clock=seen.Last().AddMinutes(1);
   RecoveryMinuteCursor.Fill(ref clock,Start.AddMinutes(244),Apply);
   Check(seen.SequenceEqual(Enumerable.Range(0,244).Select(i=>Start.AddMinutes(i))),"restore cursor divergence");
  });
  Test("gap_double_advance_fails_closed",()=>{
   DateTime clock=Start;bool threw=false;
   try{RecoveryMinuteCursor.Fill(ref clock,Start.AddMinutes(3),minute=>clock=minute.AddMinutes(2));}
   catch(InvalidDataException e){threw=e.Message=="RECOVERY_MINUTE_CURSOR_DIVERGENCE";}
   Check(threw,"double advance escaped detection");
  });
  var cases=new (string Name,int Age,bool Present,bool Expected)[]{("fresh",0,true,true),("exactly_10s",10,true,true),("stale_11s",11,true,false),("stale_29s",29,true,false),("missing_target",0,false,false)};
  foreach(var item in cases)Test("native_paper_"+item.Name,()=>Run(item.Age,item.Present,item.Expected,1));
  Test("legacy_receipt_missing_target_replay_preserved",()=>Run(0,false,true,0));
  Test("legacy_receipt_29s_replay_preserved",()=>Run(29,true,true,0));
  Test("legacy_missing_version_deserializes_v0",()=>{
   var f=JsonSerializer.Deserialize<PaperMarketFrame>("{\"Observed\":\"2026-01-05T09:00:02Z\",\"Quotes\":[]}")!;
   Check(f.QuoteGuardVersion==0,"legacy receipt treated as new");
  });
  Test("strict_future_and_crossed_reject",()=>{
   var now=Start.AddSeconds(30);
   foreach(var q in new[]{new BrokerQuote("EURUSD",now.AddTicks(1),1.1,1.1001),new BrokerQuote("EURUSD",now,1.2,1.1),new BrokerQuote("EURUSD",now,double.NaN,1.1)})
    Check(!PaperQuoteGuard.Admits(new[]{new PaperMarketFrame(now,new[]{q},1)},"EURUSD",now),"malformed quote accepted");
  });
  Test("strict_last_frame_not_prior_mark",()=>{
   var now=Start.AddSeconds(30);
   Check(!PaperQuoteGuard.Admits(new[]{new PaperMarketFrame(now.AddSeconds(-1),new[]{new BrokerQuote("EURUSD",now.AddSeconds(-1),1.1,1.1001)},1),new PaperMarketFrame(now,Array.Empty<BrokerQuote>(),1)},"EURUSD",now),"prior quote substituted for absent target");
  });
  Test("strict_mixed_version_fails",()=>{
   bool rejected=false;
   try{PaperQuoteGuard.Version(new[]{new PaperMarketFrame(Start,Array.Empty<BrokerQuote>(),0),new PaperMarketFrame(Start,Array.Empty<BrokerQuote>(),1)});}
   catch(InvalidDataException e){rejected=e.Message=="PAPER_QUOTE_GUARD_VERSION";}
   Check(rejected,"mixed-version receipt accepted");
  });
  Test("native_wallet_fixture",F3mBrokerWalletTests.Run);
  Test("native_selector_fixture",Cp220GrowthSelector.SelfTest);
  Test("native_warm_recovery_fixture",Cp220GrowthSelector.WarmRecoverySelfTest);
  Test("native_evidence_causality",F3mWalletEvidence.SelfTest);
  Test("native_seed_and_risk",F3mA5Tests.Run);
  Test("native_source15_chronology",F3mSource15Qualification.SelfTest);
  Test("native_caae_watermark",F3mHistoricalDailyInput.SelfTest);
  Console.WriteLine($"REPAIR_TESTS_PASS={n}; broker_disconnected=true; actual_journal=false");
 }
 static void Run(int age,bool present,bool expected,int version){
   var at=Start;var daily=new F3mDailyFeed(at.Date);daily.Advance(at);
   var engine=new BrokerNativeEngine(at.Date,daily,100,_=>{});
   var observed=at.AddSeconds(30);
   engine.InstallObservedLatency((id,after,due)=>{
     var quotes=present?new[]{new BrokerQuote("EURUSD",due.AddSeconds(-age),1.1002,1.1003)}:new[]{new BrokerQuote("BTCUSD",due,50000,50001)};
     var original=new[]{new PaperMarketFrame(due,quotes,version)};
     return JsonSerializer.Deserialize<PaperMarketFrame[]>(JsonSerializer.Serialize(original))!;
   },true);
   var quote=new F3mBrokerWalletQuote(observed,1.1,1.1001);
   engine.Open(new(at,observed,null,quote,null),new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)});
   var primary=engine.PrimaryHost;
   Check(primary.Requests>0,"native order path not exercised");
   Check((primary.Positions.Count>0)==expected,"native primary unexpected fill");
   if(expected&&present)Check(Math.Abs(primary.Positions.Single().EntryPrice-1.10031)<1e-12,"wrong fill");
   if(!expected)Check(primary.Account.Balance==100&&primary.Account.Margin==0&&primary.History.Count==0,"rejected fill changed wallet");
   var arms=(List<BrokerNativeEngine.Arm>)typeof(BrokerNativeEngine).GetField("arms",BindingFlags.NonPublic|BindingFlags.Instance)!.GetValue(engine)!;
   var requested=arms.Where(a=>a.Wallet.BrokerHost.Requests>0).ToArray();
   Check(requested.Length>0,"native shadow order not exercised");
   Console.WriteLine("shadow request/position: "+string.Join(",",requested.Select(a=>$"{a.Wallet.BrokerHost.FeeFactor}:{a.Wallet.BrokerHost.Requests}/{a.Wallet.BrokerHost.Positions.Count}")));
   Check(expected?requested.Where(a=>a.Wallet.BrokerHost.Positions.Count>0).Select(a=>a.Wallet.BrokerHost.FeeFactor).Distinct().Count()==2:requested.All(a=>a.Wallet.BrokerHost.Positions.Count==0),"unexpected shadow fill");
   Check(requested.Select(a=>a.Wallet.BrokerHost.FeeFactor).Distinct().OrderBy(x=>x).SequenceEqual(new[]{1d,2d}),"both cost arms not tested");
   var before=engine.PrimaryClock;engine.Tick("EURUSD",observed.AddSeconds(1),1.099,1.0991);
   Check(engine.PrimaryClock==before,"queued quote rewound clock");
   engine.Close(at.AddMinutes(1));
 }
}

```

### Test result (sanitized)
```text
PASS gap_0
PASS gap_1
PASS gap_2
PASS gap_3
PASS gap_4
PASS gap_5
PASS gap_60
PASS gap_243
PASS gap_244
PASS gap_245
PASS gap_resume_97_of_244
PASS gap_double_advance_fails_closed
shadow request/position: 1:1/1,2:1/1,1:1/0,2:1/1,1:1/0,2:1/0
PASS native_paper_fresh
shadow request/position: 1:1/1,2:1/1,1:1/0,2:1/1,1:1/0,2:1/0
PASS native_paper_exactly_10s
shadow request/position: 1:1/0,2:1/0,1:1/0,2:1/0,1:1/0,2:1/0
PASS native_paper_stale_11s
shadow request/position: 1:1/0,2:1/0,1:1/0,2:1/0,1:1/0,2:1/0
PASS native_paper_stale_29s
shadow request/position: 1:1/0,2:1/0,1:1/0,2:1/0,1:1/0,2:1/0
PASS native_paper_missing_target
shadow request/position: 1:1/1,2:1/1,1:1/1,2:1/1,1:1/1,2:1/1
PASS legacy_receipt_missing_target_replay_preserved
shadow request/position: 1:1/1,2:1/1,1:1/0,2:1/1,1:1/0,2:1/0
PASS legacy_receipt_29s_replay_preserved
PASS legacy_missing_version_deserializes_v0
PASS strict_future_and_crossed_reject
PASS strict_last_frame_not_prior_mark
PASS strict_mixed_version_fails
PASS native_wallet_fixture
PASS native_selector_fixture
PASS native_warm_recovery_fixture
PASS native_evidence_causality
PASS native_seed_and_risk
PASS native_source15_chronology
PASS native_caae_watermark
REPAIR_TESTS_PASS=30; broker_disconnected=true; actual_journal=false
ALL PORT TEST GROUPS PASSED 38
```
