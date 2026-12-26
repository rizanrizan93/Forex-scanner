# F3 Medium RC2 + receipt-versioned shadow quote guard (isolated audit candidate)

Date: 26 Dec 2026, WIB. Base exact Work branch commit 4bb3fab14940903e4aa2d2987a7e4f01c7f791ad; pinned source ZIP from artifact 17514803916 SHA256 bf3dd5a7a1aeea582fdaa123467223da6f420ee08df809ab4f93cf13c0298121. Reconstructed using the precise patch/copy order of .github/workflows/f3m110-idle-native-migration.yml and bridge C# base b997f9fb639d9f557abef10dc50af2f247519286 plus pinned bulk-reader and durable-wire patches. Existing packaged RC2 artifact 17909098583, run 51939858967: actual migration succeeded; 1,711,387 admitted sequence, cut 1,710,290, suffix 1,097, 24 shadows, donor M, sidecar 2,510,506 bytes. This is the unmodified RC2 migration, NOT this patch's validation. No raw journal or current broker access in this audit.

## Why this candidate
RC2 recipe applies the gap/diagnostics/checkpoint/sentinel patches but not the quote-validation repair. Reconstructed RC2 source confirmed PaperMarketFrame has no QuoteGuardVersion, virtual order host unconditionally consumes the current/old mark after the synchronous receipt, and BrokerOpen imposes the 10-second target-specific guard. Thus RC2 fixes recovery but does not fix the known shadow entry-price divergence. Preserve old journal receipts as version 0; newly recorded receipts version 1. For new receipt, require target exactly once in final frame, no future/crossed/nonfinite/stale (>10s) price. No old mark fallback for missing target. Existing historical replay callbacks and real broker path retain semantics. Existing mark/stop simulation is unchanged; this is entry admission, not a full spread/slippage/broker eligibility equivalence claim. No forced order or changed strategy/risk parameters.

This diff is based on RC2 rather than reapplying earlier RC1 combined diff. Retains callback identity and extends checkpoint binding to guard identity; pending receipt must be consumed exactly once before capture. Durable DTO/RC2 schema unchanged (runtime callbacks are rebound, V0 receipts stay legacy); compatibility is qualified on synthetic snapshots, not the private deployed sidecar. Exporter change preserves new receipt marker while preserving missing field on old records. No deployment, account changes, broker transport, VPS changes, production journal mutations or audit trigger.

## Terminal tests
- Full cTrader.Automate SDK build: 0 errors (27 pre-existing-style nullable/compiler warnings); 51/51 port test groups PASS, including all 50 existing RC2 groups plus new checkpoint guard group. Built token-free; do not deliver this as a live-qualified release.
- New disconnected native executable: 21/21 groups PASS; direct primary/shadow entry checks 1x/2x with contemporaneous/missing/stale receipt, no-clock-rewind, malformed target helper, mixed receipt versions, original strategy/evidence/risk suites, margin/latency and 24-cohort→42-cohort exact restored suffix.
- New checkpoint guard group: 14/14 cases (7 each cost). From legacy V0 wallet checkpoint, restore, no receipt replay during import; at fresh and exactly 10s, valid-price fills occur in test; 11s, 29s, missing target: reject all, no cash change. V0 stale and missing behavior retained intentionally. Actual request/receipt path taken and receipt consumed exactly once; native suffix equals uninterrupted candidate at same clock. Altered guard callback cannot publish checkpoint. Not evidence of an actual missed order. 
- Exporter cleaning fixture: 2/2 marker preservation (V0 omission, V1 marker); Python syntax compiles. 
- Work's already published RC2 artifact excluded these changes. Do not conflate the 51-group candidate with that artifact's 50 groups. Need Work to merge with exact current version and build its authorized package, verify compatibility of actual installed checkpoint on separately authorized no-order startup and exact suffix, verify no fallback to full restore, then DEMO stability/quote and execution checks. No new production audit while user has requested monitoring paused. No guarantee cTrader Cloud never restarts.

## Reproduction
Reconstruct RC2 from the pinned workflow as above. Apply source diff from reconstructed source root (patch -p1). Add F3M110ShadowGuardFixture.cs under port-tests and add Test("rc2_shadow_price_guard_checkpoint",F3M110ShadowGuardFixture.Run); immediately after the checkpoint wire test. Exporter diff is relative to GitHub repo root and must be handled separately, not run against VPS by this audit. Use same .NET 8.0.419 and cTrader.Automate 1.0.21. Build/test only; no credentials, broker or journal required.

### RC2_SHADOW_GUARD.patch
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
--- a/RizanF3Medium/F3mPrimaryRecoveryBinding.cs
+++ b/RizanF3Medium/F3mPrimaryRecoveryBinding.cs
@@ -14,7 +14,7 @@
         Func<V.TradeType,string,double,string,double,double,string,V.TradeResult> open,
         Func<V.Position,double,double,V.TradeResult> modify,Func<V.Position,V.TradeResult> close){
         if(host.BrokerMark!=null||host.BrokerOpen!=null||host.BrokerModify!=null||host.BrokerClose!=null||
-           host.BeforeMarketFill!=null||host.CheckpointTransportFenced)
+           (host.BeforeMarketFill!=null||host.MarketFillAdmission!=null)||host.CheckpointTransportFenced)
             throw new InvalidDataException("PRIMARY_CALLBACK_ALREADY_BOUND");
         this.host=host;this.mark=mark;this.open=open;this.modify=modify;this.close=close;
         Attach();
@@ -22,7 +22,7 @@
     void Attach(){host.BrokerMark=mark;host.BrokerOpen=open;host.BrokerModify=modify;host.BrokerClose=close;}
     internal T Fenced<T>(Host target,Func<T> capture){
         if(!ReferenceEquals(target,host)||host.CheckpointTransportFenced||host.BrokerMark!=mark||
-           host.BrokerOpen!=open||host.BrokerModify!=modify||host.BrokerClose!=close||host.BeforeMarketFill!=null)
+           host.BrokerOpen!=open||host.BrokerModify!=modify||host.BrokerClose!=close||(host.BeforeMarketFill!=null||host.MarketFillAdmission!=null))
             throw new InvalidDataException("PRIMARY_CALLBACK_IDENTITY");
         host.CheckpointTransportFenced=true;
         host.BrokerMark=null;host.BrokerOpen=null;host.BrokerModify=null;host.BrokerClose=null;
--- a/RizanF3Medium/NativeRecoveryBootstrap.cs
+++ b/RizanF3Medium/NativeRecoveryBootstrap.cs
@@ -123,7 +123,7 @@
     {
         if(lifecycle!=Lifecycle.Running||brokerWallet||_clock>boundary||_lastDataAt>=boundary)
             throw new InvalidOperationException("RECOVERY_FINANCIAL_CLOCK_CROSSES_PRIMARY_BIRTH");
-        brokerWallet=true;host.BeforeMarketFill=null;brokerCertified=boundary;
+        brokerWallet=true;host.BeforeMarketFill=null;host.MarketFillAdmission=null;brokerCertified=boundary;
         promotedHistoricalWallet=true;
         historicalCutoff=new DateTime(9998,12,31,0,0,0,DateTimeKind.Utc);
         seed.PromoteToBrokerSeeds();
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
--- a/RizanF3Medium/RizanF3MediumRobot.cs
+++ b/RizanF3Medium/RizanF3MediumRobot.cs
@@ -382,7 +382,7 @@
             var frames=new List<PaperMarketFrame>();int part=0;
             while(true){if(replayPaper.Count==0)throw new InvalidDataException("PAPER_RECEIPT_MISSING");var r=replayPaper.Dequeue();if(r.Wallet!=wallet||r.Due!=due||r.Part!=part++)throw new InvalidDataException("PAPER_RECEIPT_IDENTITY");frames.AddRange(r.Frames);if(r.Last)return frames.ToArray();}
         }
-        var path=quoteTape.Until(after,due,worker!.Cancel);
+        var path=quoteTape.Until(after,due,worker!.Cancel).Select(f=>f with{QuoteGuardVersion=PaperQuoteGuard.CurrentVersion}).ToArray();
         for(int offset=0,part=0;offset<path.Length;offset+=128,part++)journal!.Write("PaperReceipt",new PaperReceipt(wallet,due,part,offset+128>=path.Length,path.Skip(offset).Take(128).ToArray()));
         return path;
     }
@@ -718,7 +718,7 @@
             int sid=Array.IndexOf(canonical,symbol);var broker=symbols[sid];
             var direction=side==V.TradeType.Buy?TradeType.Buy:TradeType.Sell;
             var fresh=ticks[sid].LastTick;
-            var observed=Utc(Server.TimeInUtc);var reason=BrokerQuoteAdmission.Check(Utc(fresh.Time),observed,fresh.Bid,fresh.Ask,10);
+            var observed=Utc(Server.TimeInUtc);var reason=BrokerQuoteAdmission.Check(Utc(fresh.Time),observed,fresh.Bid,fresh.Ask,BrokerQuoteAdmission.OrderMaxAgeSeconds);
             if(reason!=QuoteRejection.None){quoteMetrics[sid].OrderRejected();Print("F3M_ORDER_QUOTE_REJECTED symbol={0} reason={1}; no order sent",canonical[sid],reason);return new(false,null,"BROKER_QUOTE_INVALID_OR_STALE",Capture());}
             double rounded=broker.NormalizeVolumeInUnits(volume,RoundingMode.Down);
             if(!double.IsFinite(volume)||volume<broker.VolumeInUnitsMin||volume>broker.VolumeInUnitsMax
--- a/RizanF3Medium/native_replay/ApiStubs.cs
+++ b/RizanF3Medium/native_replay/ApiStubs.cs
@@ -24,7 +24,7 @@
  void IndexHistory(){while(indexedHistory<History.Count){var h=History[indexedHistory++];var key=(h.SymbolName,h.Label);if(!historyLabels.TryGetValue(key,out var l))historyLabels[key]=l=new();l.Add(h);int first=h.Label.IndexOf('|'),second=first<0?-1:h.Label.IndexOf('|',first+1);if(second>=0){key=(h.SymbolName,h.Label.Substring(0,second+1));if(!historyBaskets.TryGetValue(key,out l))historyBaskets[key]=l=new();l.Add(h);}}}
  public IEnumerable<HistoricalTrade> HistoryForLabel(string symbol,string label){IndexHistory();return historyLabels.TryGetValue((symbol,label),out var l)?l:Array.Empty<HistoricalTrade>();}
  public IEnumerable<HistoricalTrade> HistoryForBasket(string symbol,string prefix){IndexHistory();return historyBaskets.TryGetValue((symbol,prefix),out var l)?l:Array.Empty<HistoricalTrade>();}
- public IAccount Account{get;}=new();public SymbolsCollection Symbols{get;}=new();public Symbol Symbol=>Symbols.GetSymbol(SymbolName);public string SymbolName{get;set;}="XAUUSD";public List<Position> Positions{get;}=new();public List<HistoricalTrade> History{get;}=new();public List<object> PendingOrders{get;}=new();public IServer Server{get;}=new();public LocalStorage LocalStorage{get;}=new();public TimerObject Timer{get;}=new();public MarketData MarketData{get;}=new();public Action? BeforeMarketFill;
+ public IAccount Account{get;}=new();public SymbolsCollection Symbols{get;}=new();public Symbol Symbol=>Symbols.GetSymbol(SymbolName);public string SymbolName{get;set;}="XAUUSD";public List<Position> Positions{get;}=new();public List<HistoricalTrade> History{get;}=new();public List<object> PendingOrders{get;}=new();public IServer Server{get;}=new();public LocalStorage LocalStorage{get;}=new();public TimerObject Timer{get;}=new();public MarketData MarketData{get;}=new();public Action? BeforeMarketFill;public Func<string,bool>? MarketFillAdmission;
  internal bool CheckpointTransportFenced;
  public Action? BrokerMark;
  public Func<TradeType,string,double,string,double,double,string,TradeResult>? BrokerOpen;
@@ -34,7 +34,7 @@
 
  protected TradeResult ExecuteMarketOrder(TradeType side,string symbol,double volume,string label,double sl,double tp,string comment){
   if(CheckpointTransportFenced)throw new InvalidOperationException("CHECKPOINT_TRANSPORT_FENCED");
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
@@ -12,11 +12,12 @@
             var s=host.Symbols.GetSymbol(q.Symbol);s.Bid=q.Bid;s.Ask=q.Ask;
         }
     }
-    string? checkpointReceiptWalletId;Action? checkpointReceiptCallback;bool checkpointReceiptBusy;
+    string? checkpointReceiptWalletId;Action? checkpointReceiptCallback;Func<string,bool>? checkpointReceiptAdmission;bool checkpointReceiptBusy;PaperMarketFrame[]? pendingPaperPricePath;
     internal string? CheckpointReceiptBinding(){
-        if(checkpointReceiptBusy)throw new InvalidDataException("PAPER_RECEIPT_IN_FLIGHT");
-        if(host.BeforeMarketFill==null&&checkpointReceiptCallback==null)return null;
-        if(checkpointReceiptWalletId==null||!ReferenceEquals(host.BeforeMarketFill,checkpointReceiptCallback))
+        if(checkpointReceiptBusy||pendingPaperPricePath!=null)throw new InvalidDataException("PAPER_RECEIPT_IN_FLIGHT");
+        if(host.BeforeMarketFill==null&&checkpointReceiptCallback==null&&host.MarketFillAdmission==null&&checkpointReceiptAdmission==null)return null;
+        if(checkpointReceiptWalletId==null||!ReferenceEquals(host.BeforeMarketFill,checkpointReceiptCallback)||
+           !ReferenceEquals(host.MarketFillAdmission,checkpointReceiptAdmission))
             throw new InvalidDataException("PAPER_RECEIPT_CALLBACK_UNKNOWN");
         return checkpointReceiptWalletId;
     }
@@ -24,10 +25,13 @@
         if(string.IsNullOrWhiteSpace(id)||receipt==null||checkpointReceiptBusy)throw new InvalidDataException("PAPER_RECEIPT_BINDING");
         checkpointReceiptWalletId=id;
         checkpointReceiptCallback=()=>{
-            if(checkpointReceiptBusy)throw new InvalidDataException("PAPER_RECEIPT_REENTRANT");
+            if(checkpointReceiptBusy||pendingPaperPricePath!=null)throw new InvalidDataException("PAPER_RECEIPT_REENTRANT");
             checkpointReceiptBusy=true;
             try{
-            var path=receipt(id,_clock,_clock.AddSeconds(2));
+            var due=_clock.AddSeconds(2);
+            var path=receipt(id,_clock,due);
+            if(PaperQuoteGuard.Version(path)==PaperQuoteGuard.CurrentVersion&&path[^1].Observed<due)
+                throw new InvalidDataException("PAPER_RECEIPT_BEFORE_DUE");
             foreach(var frame in path){
                 ReceiveBrokerReceipt(frame.Observed,frame.Quotes);BrokerMarketEvents++;
                 host.Mark();
@@ -38,8 +42,16 @@
                 }
                 Observe();
             }
+            pendingPaperPricePath=path;
             }finally{checkpointReceiptBusy=false;}
         };
+        checkpointReceiptAdmission=symbol=>{
+            if(checkpointReceiptBusy||pendingPaperPricePath==null)throw new InvalidDataException("PAPER_RECEIPT_MISSING");
+            var path=pendingPaperPricePath;
+            pendingPaperPricePath=null;
+            return PaperQuoteGuard.Admits(path,symbol,_clock);
+        };
         host.BeforeMarketFill=checkpointReceiptCallback;
+        host.MarketFillAdmission=checkpointReceiptAdmission;
     }
 }

```

### RC2_SHADOW_EXPORT.patch
```diff
--- a/research/f3m_cloud_port_20261219/F3M110_migration_export.py
+++ b/research/f3m_cloud_port_20261219/F3M110_migration_export.py
@@ -67,7 +67,7 @@
         return out
     if kind=='PaperReceipt':
         out=fields(d,'Wallet Due Part Last')
-        out['Frames']=[{'Observed':f['Observed'],'Quotes':[quote(q) for q in f['Quotes']]} for f in d['Frames']]
+        out['Frames']=[{'Observed':f['Observed'],'Quotes':[quote(q) for q in f['Quotes']],**({'QuoteGuardVersion':f['QuoteGuardVersion']} if 'QuoteGuardVersion' in f else {})} for f in d['Frames']]
         return out
     if kind=='Event':
         out=fields(d,'Kind Minute Observed Symbol Bid Ask EquityPeak MaximumDrawdown')

```

### port-tests/F3M110ShadowGuardFixture.cs
```csharp
using Rizan.Portfolio;
using Rizan.CTrader;
using Rizan.Virtual.API;
using System.Text.Json;
internal static class F3M110ShadowGuardFixture
{
    static readonly DateTime At=new(2026,1,5,9,0,0,DateTimeKind.Utc);
    static string Json<T>(T c)=>JsonSerializer.Serialize(c);
    static T Round<T>(T c)=>JsonSerializer.Deserialize<T>(Json(c))!;
    static void Check(bool pass,string name){if(!pass)throw new Exception(name);Console.WriteLine("PASS "+name);}
    static void Reject(Action a,string name){try{a();}catch(InvalidDataException){Check(true,name);return;}throw new Exception("EXPECTED "+name);}
    readonly record struct ReceiptCall(string Wallet,DateTime After,DateTime Due);
    sealed record Arm(NativeArmContext Scope,Simulation Wallet,List<ReceiptCall> Calls);
    static Arm Create(int cost,string id,bool altered=false,int version=1,int age=0,bool missing=false)
    {
        var ctx=new NativeArmContext(id+Guid.NewGuid(),new Dictionary<string,string?>{
            ["CP220F4_REFERENCE_ONLY"]="1",["CP220F4_SHADOW_CAPITAL"]="500",
            ["RESEARCH_F3M_NATIVE_SEED"]="broker-fixture",["RESEARCH_BTC_LEVERAGE"]="50"});
        Simulation? w=null;var calls=new List<ReceiptCall>();
        ctx.Run(()=>{
            RP.C=new ResearchCase();Period.StartYear=At.Year;SeedSettings.LastYear=At.Year;
            ReplaySizing.Reset();Cp220Execution.Reset();MacroDirection.Configure("off","");
            EarlyRiskPolicy.Configure(0,4,.5,.25,1000);BtcResearchFilter.Configure(100,.2,30);
            SeedSettings.Current=new SeedConfig(40057,0,0,0,0,0,0,4,0,0,SeedOnly:true,HandoffEquity:5000,
                Modules:new[]{new SeedModule(1010,0,0,0,0)});
            var c=new Scenario("receipt-geometry-fixture",200,cost,0,false,20.75,true,true,false,At.Year,true);
            w=new Simulation(c,new(),new(),new(new(),new()),new(new(),new()),new(),new());
            w.InitializeBrokerShadow(At.AddHours(2));
            foreach(var s in new[]{"EURUSD","XAUUSD","BTCUSD"}){
                var sym=w.BrokerHost.Symbols.GetSymbol(s);
                double ratio=s=="BTCUSD"?(altered ? .01 : .02):.005;
                sym.BindCheckpointMargin(ratio,ratio*1.01);
            }
            w.InstallObservedLatency(id,(wallet,after,due)=>{
                calls.Add(new(wallet,after,due));
                var quotes=new List<BrokerQuote>{new("XAUUSD",due,2600,2600.2),new("BTCUSD",due,50000,50012)};
                if(!missing)quotes.Add(new("EURUSD",due.AddSeconds(-age),1.1,1.1001));
                return Round(new[]{new PaperMarketFrame(due,quotes.ToArray(),version)});
            });
        });
        return new(ctx,w!,calls);
    }
    static Simulation.PaperSimulationCheckpoint Export(Arm a,string id,DateTime cap)
    {
        Simulation.PaperSimulationCheckpoint? p=null;a.Scope.Run(()=>p=a.Wallet.ExportPaperSimulation(id,cap));return p!;
    }
    static void Minute(Arm a,DateTime at,bool seed,bool stop)
    {
        a.Scope.Run(()=>{
            a.Wallet.OpenBrokerMinute(new(at,at,new(at,2600,2600.2),new(at,1.1,1.1001),new(at,50000,50012)),
                seed?new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)}:Array.Empty<SeedPoint>());
            a.Wallet.AdvanceBrokerQuote("EURUSD",new(at.AddSeconds(58),stop?1.095:1.1002,stop?1.0951:1.1003),at.AddSeconds(58));
            a.Wallet.AdvanceBrokerQuote("XAUUSD",new(at.AddSeconds(59),2600,2600.2),at.AddSeconds(59));
            a.Wallet.CloseBrokerMinute(at.AddMinutes(1));
        });
    }
    static void Test(int cost,string name,int version,int age,bool missing,bool accept)
    {
        var id="guard-"+cost+"-"+name;
        var prior=Create(cost,id,version:0);
        Minute(prior,At,false,false);
        var cutAt=At.AddMinutes(1);var cut=Round(Export(prior,id,cutAt));
        var full=Create(cost,id,version:version,age:age,missing:missing);
        Minute(full,At,false,false);
        var fresh=Create(cost,id,version:version,age:age,missing:missing);
        fresh.Scope.Run(()=>fresh.Wallet.ImportPaperSimulation(cut,id,cutAt));
        Check(fresh.Calls.Count==0&&Json(cut)==Json(Export(fresh,id,cutAt)),name+"-v0-snapshot-exact-"+cost);
        Minute(full,cutAt,true,false);Minute(fresh,cutAt,true,false);
        var next=cutAt.AddMinutes(1);var actual=Export(fresh,id,next);
        Check(fresh.Calls.Count==1&&full.Calls.SequenceEqual(fresh.Calls)&&actual.Wallet.Requests==1,name+"-receipt-consumed-once-"+cost);
        Check((actual.Wallet.Open.Length==1)==accept && (actual.Wallet.Margin>0)==accept && actual.Wallet.Closed.Length==0,name+"-target-admission-"+cost);
        Check(Json(actual)==Json(Export(full,id,next)),name+"-exact-suffix-"+cost);
        if(!accept)Check(actual.Wallet.Balance==cut.Wallet.Balance,name+"-reject-no-cash-change-"+cost);
        fresh.Scope.Run(()=>{
            fresh.Wallet.BrokerHost.MarketFillAdmission=_=>true;
            Reject(()=>fresh.Wallet.ExportPaperSimulation(id,next),name+"-altered-guard-binding-rejected-"+cost);
        });
    }
    internal static void Run(){
        foreach(var cost in new[]{1,2}){
            Test(cost,"v1-fresh",1,0,false,true);
            Test(cost,"v1-exact-10s",1,10,false,true);
            Test(cost,"v1-stale-11s",1,11,false,false);
            Test(cost,"v1-stale-29s",1,29,false,false);
            Test(cost,"v1-missing",1,0,true,false);
            Test(cost,"v0-stale",0,29,false,true);
            Test(cost,"v0-missing",0,0,true,true);
        }
        Console.WriteLine("RC2_SHADOW_GUARD_CHECKPOINT_CASES_PASS=14");
    }
}

```

### Sanitized terminal result
```text
PASS v1-fresh-v0-snapshot-exact-1
PASS v1-fresh-receipt-consumed-once-1
PASS v1-fresh-target-admission-1
PASS v1-fresh-exact-suffix-1
PASS v1-fresh-altered-guard-binding-rejected-1
PASS v1-exact-10s-v0-snapshot-exact-1
PASS v1-exact-10s-receipt-consumed-once-1
PASS v1-exact-10s-target-admission-1
PASS v1-exact-10s-exact-suffix-1
PASS v1-exact-10s-altered-guard-binding-rejected-1
PASS v1-stale-11s-v0-snapshot-exact-1
PASS v1-stale-11s-receipt-consumed-once-1
PASS v1-stale-11s-target-admission-1
PASS v1-stale-11s-exact-suffix-1
PASS v1-stale-11s-reject-no-cash-change-1
PASS v1-stale-11s-altered-guard-binding-rejected-1
PASS v1-stale-29s-v0-snapshot-exact-1
PASS v1-stale-29s-receipt-consumed-once-1
PASS v1-stale-29s-target-admission-1
PASS v1-stale-29s-exact-suffix-1
PASS v1-stale-29s-reject-no-cash-change-1
PASS v1-stale-29s-altered-guard-binding-rejected-1
PASS v1-missing-v0-snapshot-exact-1
PASS v1-missing-receipt-consumed-once-1
PASS v1-missing-target-admission-1
PASS v1-missing-exact-suffix-1
PASS v1-missing-reject-no-cash-change-1
PASS v1-missing-altered-guard-binding-rejected-1
PASS v0-stale-v0-snapshot-exact-1
PASS v0-stale-receipt-consumed-once-1
PASS v0-stale-target-admission-1
PASS v0-stale-exact-suffix-1
PASS v0-stale-altered-guard-binding-rejected-1
PASS v0-missing-v0-snapshot-exact-1
PASS v0-missing-receipt-consumed-once-1
PASS v0-missing-target-admission-1
PASS v0-missing-exact-suffix-1
PASS v0-missing-altered-guard-binding-rejected-1
PASS v1-fresh-v0-snapshot-exact-2
PASS v1-fresh-receipt-consumed-once-2
PASS v1-fresh-target-admission-2
PASS v1-fresh-exact-suffix-2
PASS v1-fresh-altered-guard-binding-rejected-2
PASS v1-exact-10s-v0-snapshot-exact-2
PASS v1-exact-10s-receipt-consumed-once-2
PASS v1-exact-10s-target-admission-2
PASS v1-exact-10s-exact-suffix-2
PASS v1-exact-10s-altered-guard-binding-rejected-2
PASS v1-stale-11s-v0-snapshot-exact-2
PASS v1-stale-11s-receipt-consumed-once-2
PASS v1-stale-11s-target-admission-2
PASS v1-stale-11s-exact-suffix-2
PASS v1-stale-11s-reject-no-cash-change-2
PASS v1-stale-11s-altered-guard-binding-rejected-2
PASS v1-stale-29s-v0-snapshot-exact-2
PASS v1-stale-29s-receipt-consumed-once-2
PASS v1-stale-29s-target-admission-2
PASS v1-stale-29s-exact-suffix-2
PASS v1-stale-29s-reject-no-cash-change-2
PASS v1-stale-29s-altered-guard-binding-rejected-2
PASS v1-missing-v0-snapshot-exact-2
PASS v1-missing-receipt-consumed-once-2
PASS v1-missing-target-admission-2
PASS v1-missing-exact-suffix-2
PASS v1-missing-reject-no-cash-change-2
PASS v1-missing-altered-guard-binding-rejected-2
PASS v0-stale-v0-snapshot-exact-2
PASS v0-stale-receipt-consumed-once-2
PASS v0-stale-target-admission-2
PASS v0-stale-exact-suffix-2
PASS v0-stale-altered-guard-binding-rejected-2
PASS v0-missing-v0-snapshot-exact-2
PASS v0-missing-receipt-consumed-once-2
PASS v0-missing-target-admission-2
PASS v0-missing-exact-suffix-2
PASS v0-missing-altered-guard-binding-rejected-2
RC2_SHADOW_GUARD_CHECKPOINT_CASES_PASS=14
ALL PORT TEST GROUPS PASSED 51
REPAIR_TESTS_PASS=21; broker_disconnected=true; actual_journal=false
EXPORT_MARKER_2_OF_2_PASS
```
