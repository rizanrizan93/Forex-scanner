using System.Globalization;
using System.Text.Json;
using System.IO.Compression;
using System.Collections.Concurrent;
using Rizan.F3m;
using cAlgo.API;
using cAlgo.API.Internals;
using V=Rizan.Virtual.API;
using VS=Rizan.Virtual.API.Internals;
using X=Rizan.Portfolio.Xau;
using File=System.IO.File;

namespace Rizan.CTrader;

public enum OrderSwitch { No,Yes }

[Robot(TimeZone=TimeZones.UTC,AccessRights=AccessRights.None)]
public sealed class RizanF3Medium : Robot
{
    [Parameter("Order",DefaultValue=OrderSwitch.No,Group="Execution")]
    public OrderSwitch Order {get;set;}
    [Parameter("Instance key",DefaultValue="F3M102",Group="Execution")]
    public string InstanceKey {get;set;}="F3M102";
    [Parameter("EURUSD symbol",DefaultValue="EURUSD",Group="Symbols")]
    public string EuroSymbol {get;set;}="EURUSD";
    [Parameter("XAUUSD symbol",DefaultValue="XAUUSD",Group="Symbols")]
    public string GoldSymbol {get;set;}="XAUUSD";
    [Parameter("BTCUSD symbol",DefaultValue="BTCUSD",Group="Symbols")]
    public string BitcoinSymbol {get;set;}="BTCUSD";
    [Parameter("Bridge WSS",DefaultValue="wss://rizan-bridge.duckdns.org:25345/f3m/portfolio",Group="Recovery")]
    public string BridgeWss{get;set;}="wss://rizan-bridge.duckdns.org:25345/f3m/portfolio";
    [Parameter("Bridge token",DefaultValue=PrivateSessionDefaults.Token,IsValueVisibleInTitle=false,Group="Recovery")]
    public string BridgeToken{get;set;}=PrivateSessionDefaults.Token;

    private readonly string[] canonical={"EURUSD","XAUUSD","BTCUSD"};
    private Symbol[] symbols=Array.Empty<Symbol>();
    private Bars[] bars=Array.Empty<Bars>();
    private Ticks[] ticks=Array.Empty<Ticks>();
    private BrokerContract[] contracts=Array.Empty<BrokerContract>();
    private BrokerNativeEngine? engine;
    private BrokerNativeSignals? signals;
    private F3mDailyFeed? daily;
    private DateTime logical,birth,lastTick,lastSnapshotPoll,lastTelemetry;
    private X.ExternalSnapshot? snapshot;
    private bool opened,faulted,foreign,restoring;
    private bool[] openSymbols=new bool[3];
    private Row?[] observedBars=new Row?[3];
    private string prefix="";
    private IEngineJournal? journal;
    private EngineWorker? worker;private MainThreadGate? main;
    private PortfolioRecoveryConnection? session;
    private NativeBootstrapFactory? bootstrap;
    private long accountNumber;private double leverage;private bool liveAccount;
    private string[] mapped=Array.Empty<string>();
    private volatile bool ready;
    private volatile string startupStage="initializing";
    private bool bootstrapJournalOpen;
    private DateTime lastStartupRecord,lastStartupUi;
    private int loadingSymbol=-1;
    private readonly EquityDrawdownTracker actualDrawdown=new();
    private MarketObservation? currentObservation;
    private readonly ObservedQuoteTape quoteTape=new();
    private readonly Queue<PaperReceipt> replayPaper=new();
    private readonly ConcurrentDictionary<long,byte> deliveredClosed=new();
    private DateTime lastHeartbeat;
    private int historyCount=-1;
    private V.HistoricalTrade[] closedCache=Array.Empty<V.HistoricalTrade>();
    private BrokerState? cached;
    private readonly Queue<BrokerResult> replayResults=new();
    private readonly HashSet<long> booked=new();

    protected override void OnStart()
    {
        try
        {
            if(string.IsNullOrWhiteSpace(InstanceKey)||InstanceKey.Length>12||
                InstanceKey.Any(c=>!char.IsLetterOrDigit(c)))throw new InvalidOperationException("INSTANCE_KEY_ALPHANUMERIC_1_TO_12");
            if(Account.Asset.Name!="USD"||Account.AccountType!=AccountType.Hedged)
                throw new InvalidOperationException("F3M_REQUIRES_USD_HEDGED_ACCOUNT");
            Print("F3M_STARTUP build=1.0.2 order={0} instance={1}",Order,InstanceKey);
            prefix="F3M:"+InstanceKey+"|";
            symbols=new[]{EuroSymbol,GoldSymbol,BitcoinSymbol}.Select(Symbols.GetSymbol).ToArray();
            if(symbols.Any(s=>s==null)||symbols.Select(s=>s.Name).Distinct().Count()!=3)
                throw new InvalidOperationException("SYMBOL_MAPPING_INVALID");
            bars=symbols.Select(s=>MarketData.GetBars(TimeFrame.Minute,s.Name)).ToArray();
            ticks=symbols.Select(s=>MarketData.GetTicks(s.Name)).ToArray();
            contracts=symbols.Select(s=>new BrokerContract(s.PipSize,s.PipValue,s.TickSize,
                s.VolumeInUnitsMin,s.VolumeInUnitsMax,s.VolumeInUnitsStep,
                s.GetEstimatedMargin(TradeType.Buy,s.VolumeInUnitsMin)/(s.VolumeInUnitsMin*s.Ask),
                s.GetEstimatedMargin(TradeType.Sell,s.VolumeInUnitsMin)/(s.VolumeInUnitsMin*s.Ask),Account.PreciseLeverage)).ToArray();
            birth=Utc(Server.TimeInUtc).Date;accountNumber=Account.Number;leverage=Account.PreciseLeverage;liveAccount=Account.IsLive;mapped=symbols.Select(s=>s.Name).ToArray();
            if(string.IsNullOrWhiteSpace(BridgeToken)||BridgeToken.Length<32)throw new InvalidOperationException("PRIVATE_BRIDGE_TOKEN_REQUIRED");
            worker=new(Fault);main=new(BeginInvokeOnMainThread,worker.Cancel);
            ticks[0].Tick+=EuroTick;ticks[1].Tick+=GoldTick;ticks[2].Tick+=BitcoinTick;
            Timer.Start(TimeSpan.FromSeconds(1));
            worker.Post(StartEngine);
        }
        catch(Exception error){Fault(error);Stop();}
    }

    private void StartEngine(){
        startupStage="bridge_connect";
        session=new PortfolioRecoveryConnection(_=>Task.FromResult(new PortfolioBridgeClient(new Uri(BridgeWss),TimeSpan.FromSeconds(30),new CloudPortfolioWire(BeginInvokeOnMainThread))),accountNumber.ToString(CultureInfo.InvariantCulture),BridgeToken);
        session.Reconnect(worker!.Cancel).GetAwaiter().GetResult();
        startupStage="journal_open";
        BeginInvokeOnMainThread(()=>Print("F3M_BRIDGE_CONNECTED account={0}",accountNumber));
        journal=new CloudBrokerJournal(session,InstanceKey+"_"+Order+"_V4",worker.Cancel);
        if(journal.Exists){Restore();_ = ReadHistory(logical);}else Initialize();
        startupStage="macro_snapshot";
        PollSnapshot(main!.Invoke(()=>Utc(Server.TimeInUtc)));
        main.Invoke(()=>{
            ready=true;startupStage="ready";
            Print("F3M_READY order={0} account={1} live={2} virtual_wallets={3} donor={4} restored={5}",Order,accountNumber,liveAccount,engine!.ActiveShadowWallets,engine.Mode,journal.Exists);
        });
    }
    private (Row[][] Prices,DateTime Certified) ReadHistory(DateTime since){
        for(int sid=0;sid<3;sid++){
            int index=sid;loadingSymbol=sid;SetStartupStage("history_"+canonical[sid]);
            while(main!.Invoke(()=>bars[index].Count==0||Utc(bars[index].OpenTimes[0])>since)){
                worker!.Cancel.ThrowIfCancellationRequested();
                int added=AsyncSdkOperation.Wait<int>(BeginInvokeOnMainThread,
                    callback=>bars[index].LoadMoreHistoryAsync(args=>callback(args.Count)),worker.Cancel,Pulse);
                Pulse();if(added==0)break;
            }
            ReportStartupProgress(true);
        }
        loadingSymbol=-1;SetStartupStage("history_copy");
        return main!.Invoke(()=>{
            var cutoff=Floor(Utc(Server.TimeInUtc));
            var result=new Row[3][];
            for(int sid=0;sid<3;sid++){
                if(bars[sid].Count==0||Utc(bars[sid].OpenTimes[0])>since.AddDays(7))throw new InvalidDataException("BROKER_M1_HISTORY_COVERAGE_INCOMPLETE_"+canonical[sid]);
                var list=new List<Row>();
                for(int i=0;i<bars[sid].Count;i++){var at=Utc(bars[sid].OpenTimes[i]);if(at>=since&&at<cutoff)list.Add(Bar(sid,i));}
                result[sid]=list.ToArray();
            }
            return(result,cutoff);
        });
    }
    private void Initialize(){
        birth=main!.Invoke(()=>Utc(Server.TimeInUtc).Date);
        if(Order==OrderSwitch.Yes&&main.Invoke(()=>Positions.Any(p=>p.Label.StartsWith(prefix,StringComparison.Ordinal))))throw new InvalidOperationException("MANAGED_POSITIONS_EXIST_WITHOUT_MATCHING_JOURNAL");
        bootstrap=new(birth){Pulse=Pulse};double balance=Order==OrderSwitch.Yes?main.Invoke(()=>Account.Balance):100;
        var header=new JournalHeader(4,accountNumber,InstanceKey,Order.ToString(),mapped,birth,balance,bootstrap.FeatureStart,typeof(RizanF3Medium).Module.ModuleVersionId.ToString(),contracts);
        journal!.Write("Header",header);journal.Flush();bootstrapJournalOpen=true;SetStartupStage("history_prepare");
        DateTime since=bootstrap.FeatureStart;
        for(int round=0;;round++){
            worker!.Cancel.ThrowIfCancellationRequested();
            var input=ReadHistory(since);
            if(input.Certified<=bootstrap.Certified)break;
            SetStartupStage("history_admission");
            JsonElement response=default;
            for(int attempt=0;attempt<12;attempt++){
                response=session!.HistoryAdmission(new DateTimeOffset(bootstrap.FeatureStart).ToUnixTimeSeconds()/60,new DateTimeOffset(input.Certified).ToUnixTimeSeconds()/60,worker.Cancel).GetAwaiter().GetResult();
                if(response.GetProperty("ready").GetBoolean())break;
                Task.Delay(TimeSpan.FromSeconds(5),worker.Cancel).GetAwaiter().GetResult();
            }
            var metadata=new HistoricalMetadata(response);
            // Costs and admission come from the frozen prefix plus certified tail.
            // Broker prices are the only historical market prices used here.
            var prefixRows=bootstrap.Xau.Rows.TakeLast(50).ToArray();
            input.Prices[1]=metadata.Apply(prefixRows.Concat(input.Prices[1]).ToArray()).Skip(prefixRows.Length).ToArray();
            SetStartupStage("bootstrap_input_journal");
            for(int sid=0;sid<3;sid++)
                for(int offset=0;offset<input.Prices[sid].Length;offset+=2048)
                    journal.Write("Bootstrap",BootstrapChunk.Pack(sid,input.Prices[sid].Skip(offset).Take(2048).ToArray()));
            journal.Flush();
            SetStartupStage("bootstrap_signal_replay");
            bootstrap.Supply(input.Prices[0],input.Prices[1],input.Prices[2],input.Certified);
            SetStartupStage("bootstrap_financial_replay");
            bootstrap.Replay();since=input.Certified;
            BeginInvokeOnMainThread(()=>Print("F3M_BOOTSTRAP replayed_through={0:O} native_wallets={1}",bootstrap.Certified,bootstrap.Recovery.Older.Count));
            if(Floor(main.Invoke(()=>Utc(Server.TimeInUtc)))==input.Certified)break;
            if(round>=30)throw new InvalidOperationException("BOOTSTRAP_CANNOT_CATCH_CURRENT_FEED");
        }
        bootstrap.Complete();daily=bootstrap.Daily;signals=bootstrap.Signals;logical=bootstrap.Certified;
        SetStartupStage("engine_create");CreateEngine(balance);
        journal.Write("Ready",new BootstrapReady(logical));journal.Flush();bootstrapJournalOpen=false;
    }
    private void SetStartupStage(string stage){startupStage=stage;ReportStartupProgress(true);}
    private void ReportStartupProgress(bool force=false){
        if(worker==null||main==null)return;
        var now=DateTime.UtcNow;if(!force&&now-lastStartupRecord<TimeSpan.FromSeconds(10))return;
        lastStartupRecord=now;int sid=loadingSymbol;
        var progress=main.Invoke(()=>new StartupProgress(startupStage,Utc(Server.TimeInUtc),
            sid<0?null:canonical[sid],sid<0?0:bars[sid].Count,
            sid>=0&&bars[sid].Count>0?Utc(bars[sid].OpenTimes[0]):null,
            bootstrap?.FeatureStart,GC.GetTotalMemory(false)/(1024d*1024d)));
        BeginInvokeOnMainThread(()=>Print("F3M_STARTUP_PROGRESS stage={0} symbol={1} bars={2} first={3:O} requested={4:O} managed_mb={5:F1}",progress.Stage,progress.Symbol??"-",progress.Bars,progress.First,progress.Requested,progress.ManagedMb));
        if(bootstrapJournalOpen&&!restoring){journal!.Write("Warm",progress);journal.Flush();}
    }
    private void Pulse(){
        var now=DateTime.UtcNow;if(now-lastHeartbeat<TimeSpan.FromSeconds(10))return;
        worker!.Cancel.ThrowIfCancellationRequested();session!.Heartbeat(worker.Cancel).GetAwaiter().GetResult();lastHeartbeat=now;ReportStartupProgress();
    }
    private void Restore(){
        restoring=true;startupStage="journal_restore";
        using var records=journal!.Read().GetEnumerator();
        if(!records.MoveNext()||records.Current.Kind!="Header")throw new InvalidDataException("JOURNAL_HEADER_MISSING");
        var header=records.Current.Data.Deserialize<JournalHeader>()!;
        if(header.Version!=4||header.Account!=accountNumber||header.Key!=InstanceKey||header.Order!=Order.ToString()||!header.Symbols.SequenceEqual(mapped)||header.Build!=typeof(RizanF3Medium).Module.ModuleVersionId.ToString())throw new InvalidDataException("JOURNAL_CONFIGURATION_OR_BUILD_MISMATCH");
        contracts=header.Contracts;birth=header.Birth;main!.Invoke(()=>historyCount=-1);bootstrap=new(birth){Pulse=Pulse};
        var prices=new[]{new List<Row>(),new List<Row>(),new List<Row>()};bool booted=false,has=records.MoveNext();double oldPeak=0,oldDd=0;
        while(has){
            var row=records.Current;
            if(row.Kind=="Header"){
                if(booted)throw new InvalidDataException("NEW_BOOTSTRAP_HEADER_AFTER_READY");
                var nextHeader=row.Data.Deserialize<JournalHeader>()!;
                if(nextHeader.Version!=4||nextHeader.Account!=accountNumber||nextHeader.Key!=InstanceKey||nextHeader.Order!=Order.ToString()||!nextHeader.Symbols.SequenceEqual(mapped)||nextHeader.Build!=typeof(RizanF3Medium).Module.ModuleVersionId.ToString())throw new InvalidDataException("JOURNAL_CONFIGURATION_OR_BUILD_MISMATCH");
                header=nextHeader;contracts=header.Contracts;birth=header.Birth;main!.Invoke(()=>historyCount=-1);bootstrap.Dispose();bootstrap=new(birth){Pulse=Pulse};
                for(int j=0;j<3;j++)prices[j]=new();has=records.MoveNext();continue;
            }
            if(row.Kind=="Warm"){
                if(booted)throw new InvalidDataException("STARTUP_PROGRESS_AFTER_READY");
                has=records.MoveNext();continue;
            }
            if(row.Kind=="Bootstrap"){
                if(booted)throw new InvalidDataException("BOOTSTRAP_AFTER_READY");
                var chunk=row.Data.Deserialize<BootstrapChunk>()!;prices[chunk.Symbol].AddRange(chunk.Unpack());has=records.MoveNext();continue;
            }
            if(row.Kind=="Ready"){
                if(booted)throw new InvalidDataException("DUPLICATE_READY");
                var at=row.Data.Deserialize<BootstrapReady>()!.Certified;
                bootstrap.Supply(prices[0].ToArray(),prices[1].ToArray(),prices[2].ToArray(),at);
                for(int j=0;j<3;j++)prices[j]=new();
                bootstrap.Replay();bootstrap.Complete();daily=bootstrap.Daily;signals=bootstrap.Signals;logical=at;
                CreateEngine(header.InitialBalance);booted=true;has=records.MoveNext();continue;
            }
            if(row.Kind!="Event"||!booted)throw new InvalidDataException("JOURNAL_UNEXPECTED_RECORD");
            var item=row.Data.Deserialize<MarketEvent>()!;oldPeak=Math.Max(oldPeak,item.EquityPeak);oldDd=Math.Max(oldDd,item.MaximumDrawdown);if(item.State is {} state){oldPeak=Math.Max(oldPeak,state.EquityPeak);oldDd=Math.Max(oldDd,state.MaximumDrawdown);}
            int claims=0;has=records.MoveNext();
            while(has&&records.Current.Kind!="Event"){
                var receipt=records.Current;
                if(receipt.Kind=="Claim")claims++;
                else if(receipt.Kind=="Result")replayResults.Enqueue(receipt.Data.Deserialize<BrokerResult>()!);
                else if(receipt.Kind=="PaperReceipt")replayPaper.Enqueue(receipt.Data.Deserialize<PaperReceipt>()!);
                else throw new InvalidDataException("JOURNAL_TRANSACTION_FORMAT");has=records.MoveNext();
            }
            if(claims!=replayResults.Count)throw new InvalidDataException("BROKER_RESULT_UNCERTAIN_RECONCILIATION_REQUIRED");
            Apply(item);Pulse();
            if(replayResults.Count!=0||replayPaper.Count!=0)throw new InvalidDataException("JOURNAL_UNUSED_RECEIPT");
        }
        if(!booted){
            // No Ready/Event means this generation could not have called the broker.
            // Keep its audit trail and restart only the unpublished bootstrap.
            for(int j=0;j<3;j++)prices[j]=new();bootstrap.Dispose();restoring=false;
            Initialize();return;
        }
        main!.Invoke(()=>actualDrawdown.Restore(oldPeak,oldDd));
        restoring=false;
        BeginInvokeOnMainThread(()=>Print("F3M_JOURNAL_RESTORED last_minute={0:O} wallets={1}",logical,engine!.ActiveShadowWallets));
    }
    private PaperMarketFrame[] PaperFill(string wallet,DateTime after,DateTime due){
        if(restoring){
            var frames=new List<PaperMarketFrame>();int part=0;
            while(true){if(replayPaper.Count==0)throw new InvalidDataException("PAPER_RECEIPT_MISSING");var r=replayPaper.Dequeue();if(r.Wallet!=wallet||r.Due!=due||r.Part!=part++)throw new InvalidDataException("PAPER_RECEIPT_IDENTITY");frames.AddRange(r.Frames);if(r.Last)return frames.ToArray();}
        }
        var path=quoteTape.Until(after,due,worker!.Cancel);
        for(int offset=0,part=0;offset<path.Length;offset+=128,part++)journal!.Write("PaperReceipt",new PaperReceipt(wallet,due,part,offset+128>=path.Length,path.Skip(offset).Take(128).ToArray()));
        return path;
    }
    private void CreateEngine(double balance)
    {
        engine=new(birth,daily!,balance,host=>
        {
            ConfigureSymbols(host);
            if(Order==OrderSwitch.Yes)
            {
                host.BrokerMark=()=>{if(cached!=null)Sync(host,cached);};
                host.BrokerOpen=(side,symbol,volume,label,sl,tp,comment)=>BrokerOpen(host,side,symbol,volume,label,sl,tp,comment);
                host.BrokerModify=(position,sl,tp)=>BrokerModify(host,position,sl,tp);
                host.BrokerClose=position=>BrokerClose(host,position);
            }
        },ConfigureSymbols,bootstrap!.Recovery);
        engine.InstallObservedLatency(PaperFill,Order==OrderSwitch.No);
    }

    private void ConfigureSymbols(Host host)
    {
        for(int i=0;i<3;i++)
        {
            var actual=contracts[i];var model=host.Symbols.GetSymbol(canonical[i]);
            model.MarketHours.Calendar=at=>false;
            // All wallets see the same broker contract; each retains its own cash.
            model.BrokerPipSize=actual.PipSize;model.BrokerPipValue=actual.PipValue;
            model.BrokerTickSize=actual.TickSize;model.BrokerMinimum=actual.Minimum;
            model.BrokerMaximum=actual.Maximum;model.BrokerStep=actual.Step;
            model.BrokerMargin=(side,volume)=>volume*model.Ask*(side==V.TradeType.Buy?actual.LongRatio:actual.ShortRatio);
            model.Leverage=actual.Leverage;
        }
        host.Account.PreciseLeverage=leverage;
    }

    private void Warm(MarketFrame frame)=>Source(()=>signals!.Warm(frame.At,frame.Eur,frame.Xau,frame.Btc));
    private void Source(Action action)=>bootstrap!.SourceScope.Run(action);
    private T Source<T>(Func<T> action){T value=default!;bootstrap!.SourceScope.Run(()=>value=action());return value;}
    private MarketObservation ObserveMarket(){
        actualDrawdown.Observe(Account.Equity);
        var now=Utc(Server.TimeInUtc);var latest=ticks.Select(t=>t.LastTick).ToArray();
        var quotes=latest.Select((q,i)=>new BrokerQuote(canonical[i],Utc(q.Time),q.Bid,q.Ask)).Where(q=>q.At<=now&&q.Bid>0&&q.Ask>=q.Bid).ToArray();
        quoteTape.Add(new(now,quotes));
        return new(now,latest,symbols.Select(s=>s.MarketHours.IsOpened(now)).ToArray(),Order==OrderSwitch.Yes?Capture():null,actualDrawdown.Peak,actualDrawdown.Maximum);
    }
    private void EuroTick(TicksTickEventArgs args)=>Receive(0,args.Ticks.LastTick);
    private void GoldTick(TicksTickEventArgs args)=>Receive(1,args.Ticks.LastTick);
    private void BitcoinTick(TicksTickEventArgs args)=>Receive(2,args.Ticks.LastTick);

    private void Receive(int sid,Tick tick){
        if(faulted)return;
        if(!ready){actualDrawdown.Observe(Account.Equity);return;}
        try{
            var observation=ObserveMarket();
            worker!.Post(()=>{
                currentObservation=observation;var observed=observation.Observed;
                if(observed<lastTick)return;lastTick=observed;Advance(observed);
                if(opened&&openSymbols[sid]&&Floor(observed)==logical){
                    if(!double.IsFinite(tick.Bid)||!double.IsFinite(tick.Ask)||tick.Bid<=0||tick.Ask<tick.Bid||Utc(tick.Time)>observed)throw new InvalidDataException("INVALID_BROKER_QUOTE");
                    Record(new("Tick",logical,observed,Symbol:canonical[sid],Bid:tick.Bid,Ask:tick.Ask));
                }
            });
        }catch(Exception e){Fault(e);}
    }
    protected override void OnTimer(){
        if(faulted)return;
        try{
            if(!ready){
                actualDrawdown.Observe(Account.Equity);var now=Utc(Server.TimeInUtc);
                if(now-lastStartupUi>=TimeSpan.FromSeconds(10)){lastStartupUi=now;Print("F3M_STARTUP_WAIT stage={0} managed_mb={1:F1}",startupStage,GC.GetTotalMemory(false)/(1024d*1024d));}
                return;
            }
            var observation=ObserveMarket();
            worker!.Post(()=>{
                currentObservation=observation;var now=observation.Observed;
                PollSnapshot(now);Advance(now);journal!.Flush();
                if(now>=lastTelemetry.AddSeconds(60)){
                    lastTelemetry=now;
                    var h=engine!.PrimaryHost;var mode=engine.Mode;var bal=h.Account.Balance;var eq=h.Account.Equity;var margin=h.Account.Margin;var count=h.Positions.Count;var dd=observation.MaximumDrawdown;var valid=ValidSnapshot(now);int wallets=engine.ActiveShadowWallets;
                    BeginInvokeOnMainThread(()=>Print("F3M_STATUS order={0} donor={1} balance={2:F2} equity={3:F2} margin={4:F2} positions={5} XAU_snapshot={6} shadows={7} actual_account_floating_dd_pct={8:F4}",Order,mode,bal,eq,margin,count,valid,wallets,100*dd));
                }
            });
        }catch(Exception e){Fault(e);}
    }
    private void Advance(DateTime now)
    {
        if(now<birth)return;
        if(opened&&now>=logical.AddMinutes(1))
        {
            var end=logical.AddMinutes(1);
            Record(new("Close",logical,now,Frame:new(logical,observedBars[0],observedBars[1],observedBars[2])));
            logical=end;opened=false;
        }
        // Recover feature chronology only from the broker's completed bars. No
        // fabricated intraminute path or historical broker orders are generated.
        while(!opened&&logical<Floor(now))
        {
            var rows=new Row?[3];
            rows=main!.Invoke(()=>{
                var result=new Row?[3];for(int sid=0;sid<3;sid++){int index=bars[sid].OpenTimes.GetIndexByExactTime(logical);if(index>=0)result[sid]=Bar(sid,index);}return result;
            });
            if(rows[1] is Row gold)rows[1]=gold with{Roll=RollAt(gold.At)};
            Record(new("Gap",logical,now,Frame:new(logical,rows[0],rows[1],rows[2])));
            logical=logical.AddMinutes(1);
        }
        if(opened||logical!=Floor(now))return;
        var quotes=new Row?[3];bool any=false;
        for(int sid=0;sid<3;sid++)
        {
            if(currentObservation==null||!currentObservation.Open[sid])continue;
            var tick=currentObservation.Ticks[sid];
            if(Utc(tick.Time)>now||Floor(Utc(tick.Time))!=logical||now-Utc(tick.Time)>TimeSpan.FromSeconds(15))return;
            quotes[sid]=new(logical,tick.Bid,tick.Bid,tick.Bid,tick.Bid,tick.Ask-tick.Bid,sid==1?RollAt(logical):0,false,false);
            any=true;
        }
        if(any)Record(new("Open",logical,now,Frame:new(logical,quotes[0],quotes[1],quotes[2]),Snapshot:snapshot));
    }

    private void Record(MarketEvent item)
    {
        if(Order==OrderSwitch.Yes)item=item with{State=currentObservation?.State??throw new InvalidDataException("BROKER_OBSERVATION_MISSING")};
        item=item with{EquityPeak=currentObservation?.EquityPeak??0,MaximumDrawdown=currentObservation?.MaximumDrawdown??0};
        journal!.Write("Event",item);
        Apply(item);
    }

    private void Apply(MarketEvent item)
    {
        if(Order==OrderSwitch.Yes&&item.State!=null&&item.State.Observed>=engine!.PrimaryClock){cached=item.State;foreign=cached.Foreign;Sync(engine.PrimaryHost,cached);}
        if(item.Kind=="Open")
        {
            var f=item.Frame!;var selected=Source(()=>signals!.Open(f.At,f.Eur,f.Xau,f.Btc));
            var external=item.Snapshot;
            bool current=SnapshotValid(external,item.Observed);
            var frame=new F3mBrokerWalletOpening(f.At,item.Observed,Quote(f.Xau,item.Observed),
                Quote(f.Eur,item.Observed),Quote(f.Btc,item.Observed),signals.PreviousXau,
                XauRoll:f.Xau?.Roll??0,
                XauBuyOk:current&&ExternalAllowed(external!,1,f.At),
                XauSellOk:current&&ExternalAllowed(external!,-1,f.At),XauSignal:selected.Xau,EurSignal:selected.Eur,
                BtcSignal:selected.Btc,XauConfirmation:selected.Confirmation,XauSnapshot:current?external:null);
            engine!.LatestBtc(signals.PreviousBtc);
            engine.Open(frame,selected.Seeds);
            openSymbols=new[]{f.Eur.HasValue,f.Xau.HasValue,f.Btc.HasValue};
            observedBars=new[]{f.Eur,f.Xau,f.Btc};
            logical=f.At;opened=true;
        }
        else if(item.Kind=="Tick")
        {
            int sid=Array.IndexOf(canonical,item.Symbol);
            if(sid<0||observedBars[sid] is not Row prior)throw new InvalidDataException("TICK_WITHOUT_OPENING_QUOTE");
            observedBars[sid]=prior with{High=Math.Max(prior.High,item.Bid),Low=Math.Min(prior.Low,item.Bid),Close=item.Bid};
            engine!.Tick(item.Symbol!,item.Observed,item.Bid,item.Ask);
        }
        else if(item.Kind=="Close")
        {
            var f=item.Frame!;
            engine!.Close(item.Observed);
            Source(()=>signals!.Close(f.At,f.Eur,f.Xau,f.Btc));
            logical=f.At.AddMinutes(1);opened=false;
        }
        else if(item.Kind=="Gap")
        {
            var f=item.Frame!;
            Source(()=>signals!.Warm(f.At,f.Eur,f.Xau,f.Btc));
            logical=f.At.AddMinutes(1);opened=false;
        }
        else throw new InvalidDataException("UNKNOWN_MARKET_EVENT");
    }

    private static F3mBrokerWalletQuote? Quote(Row? row,DateTime observed)=>row is Row r
        ?new(observed,r.Open,r.Open+r.Spread):null;

    private int RollAt(DateTime at)=>signals?.PreviousXau is Row prior?checked(prior.Roll+(int)(HistoricalMetadata.RollCounter(at)-HistoricalMetadata.RollCounter(prior.At))):checked((int)HistoricalMetadata.RollCounter(at));
    private Row Bar(int sid,int index)=>new(Utc(bars[sid].OpenTimes[index]),bars[sid].OpenPrices[index],
        bars[sid].HighPrices[index],bars[sid].LowPrices[index],bars[sid].ClosePrices[index],
        sid==0?.00001:sid==2?0:symbols[sid].Ask-symbols[sid].Bid,0,false,false);

    private void PollSnapshot(DateTime now){
        if(now<lastSnapshotPoll.AddSeconds(30))return;lastSnapshotPoll=now;
        var reply=session!.GetSnapshot(worker!.Cancel).GetAwaiter().GetResult();
        var data=reply.GetProperty("data");
        var received=data.ValueKind==JsonValueKind.Null?null:CausalSnapshotJson.Read(data.GetRawText());
        if(SnapshotValid(received,now))snapshot=received;
        else BeginInvokeOnMainThread(()=>Print("F3M_XAU_SNAPSHOT_WAITING_FOR_CURRENT_MACRO_AND_NEWS"));
    }
    private bool ValidSnapshot(DateTime now)=>SnapshotValid(snapshot,now);
    private static bool ExternalAllowed(X.ExternalSnapshot value,int side,DateTime at)
    {
        var macro=side==1?value.Dfii10:value.Dgs10;
        if(macro==null||!double.IsFinite(macro.Delta)||macro.AvailableUtc.Kind!=DateTimeKind.Utc
            ||macro.AvailableUtc>at||at-macro.AvailableUtc>TimeSpan.FromDays(7)||side*macro.Delta>0)return false;
        var categories=new[]{"NFP","CPI","PPI","JOLTS","ECI","FOMC"};
        return !value.Events.Any(e=>categories.Contains(e.Category)&&e.AtUtc>=at.AddMinutes(-30)&&e.AtUtc<=at.AddMinutes(495));
    }
    private static bool SnapshotValid(X.ExternalSnapshot? input,DateTime now)=>input is {} s&&
        s.ProducedUtc.Kind==DateTimeKind.Utc&&s.ProducedUtc<=now&&now-s.ProducedUtc<=TimeSpan.FromSeconds(180)
        &&s.ForexFactoryOk&&s.BlsOk&&s.CoverageFromUtc<=Floor(now).AddMinutes(-30)
        &&s.CoverageToUtc>=Floor(now).AddMinutes(495)&&s.Dgs10!=null&&s.Dfii10!=null
        &&double.IsFinite(s.Dgs10.Delta)&&double.IsFinite(s.Dfii10.Delta)
        &&s.Dgs10.AvailableUtc<=now&&s.Dfii10.AvailableUtc<=now;

    private BrokerState Capture(){
        var positions=Positions.Where(p=>p.Label.StartsWith(prefix,StringComparison.Ordinal)).Select(ToVirtual).ToArray();
        if(historyCount!=History.Count){
            historyCount=History.Count;
            closedCache=History.Where(h=>h.Label.StartsWith(prefix,StringComparison.Ordinal)&&Utc(h.EntryTime)>=birth).GroupBy(h=>h.PositionId).Select(group=>{
                var h=group.OrderBy(h=>h.ClosingTime).Last();int sid=Array.FindIndex(symbols,s=>s.Name==h.SymbolName);
                if(sid<0)throw new InvalidDataException("MANAGED_SYMBOL_NOT_MAPPED");
                return new V.HistoricalTrade{PositionId=checked((int)h.PositionId),SymbolName=canonical[sid],Label=h.Label.Substring(prefix.Length),Comment=h.Comment??"",EntryTime=Utc(h.EntryTime),ClosingTime=Utc(h.ClosingTime),EntryPrice=h.EntryPrice,ExitPrice=h.ClosingPrice,VolumeInUnits=group.Sum(h=>h.VolumeInUnits),TradeType=h.TradeType==TradeType.Buy?V.TradeType.Buy:V.TradeType.Sell,GrossProfit=group.Sum(h=>h.GrossProfit),Commissions=group.Sum(h=>h.Commissions),Swap=group.Sum(h=>h.Swap),NetProfit=group.Sum(h=>h.NetProfit)};
            }).ToArray();
        }
        bool other=Positions.Any(p=>!p.Label.StartsWith(prefix,StringComparison.Ordinal))||PendingOrders.Any();
        var now=Utc(Server.TimeInUtc);var quotes=ticks.Select((t,i)=>new BrokerQuote(canonical[i],Utc(t.LastTick.Time),t.LastTick.Bid,t.LastTick.Ask)).Where(q=>q.At<=now&&q.Bid>0&&q.Ask>=q.Bid).ToArray();
        actualDrawdown.Observe(Account.Equity);
        return new(Account.Balance,Account.Equity,Account.Margin,positions,closedCache.Where(h=>!deliveredClosed.ContainsKey(h.PositionId)).ToArray(),other,now,quotes,actualDrawdown.Peak,actualDrawdown.Maximum);
    }
    private V.Position ToVirtual(Position p)
    {
        int sid=Array.FindIndex(symbols,s=>s.Name==p.SymbolName);
        if(sid<0)throw new InvalidDataException("MANAGED_SYMBOL_NOT_MAPPED");
        return new(){Id=p.Id,SymbolName=canonical[sid],Label=p.Label.Substring(prefix.Length),
            EntryTime=Utc(p.EntryTime),EntryPrice=p.EntryPrice,VolumeInUnits=p.VolumeInUnits,
            TradeType=p.TradeType==TradeType.Buy?V.TradeType.Buy:V.TradeType.Sell,
            StopLoss=p.StopLoss,TakeProfit=p.TakeProfit,Commissions=p.Commissions,Swap=p.Swap,
            NetProfit=p.NetProfit,Comment=p.Comment??""};
    }

    private void Sync(Host host,BrokerState state)
    {
        host.Account.Balance=state.Balance;host.Account.Equity=state.Equity;host.Account.Margin=state.Margin;
        foreach(var closed in state.Closed)if(booked.Add(closed.PositionId)){host.History.Add(closed);deliveredClosed.TryAdd(closed.PositionId,0);}
        var ids=state.Positions.Select(p=>p.Id).ToHashSet();
        host.Positions.RemoveAll(p=>!ids.Contains(p.Id));
        foreach(var p in state.Positions)
        {
            var old=host.Positions.FirstOrDefault(v=>v.Id==p.Id);
            if(old==null)host.Positions.Add(p);
            else
            {
                old.StopLoss=p.StopLoss;old.TakeProfit=p.TakeProfit;old.VolumeInUnits=p.VolumeInUnits;
                old.EntryPrice=p.EntryPrice;old.Commissions=p.Commissions;old.Swap=p.Swap;old.NetProfit=p.NetProfit;
            }
        }
        host.PendingOrders.Clear();if(state.Foreign)host.PendingOrders.Add(new object());
    }

    private V.TradeResult BrokerOpen(Host host,V.TradeType side,string symbol,double volume,
        string label,double sl,double tp,string comment)
    {
        string request=FormattableString.Invariant($"OPEN|{side}|{symbol}|{volume:R}|{label}|{sl:R}|{tp:R}");
        return Transaction(host,request,()=>
        {
            if(Order!=OrderSwitch.Yes||faulted||Positions.Any(p=>!p.Label.StartsWith(prefix,StringComparison.Ordinal))||PendingOrders.Any())return new(false,null,"ORDER_NOT_AUTHORIZED",Capture());
            int sid=Array.IndexOf(canonical,symbol);var broker=symbols[sid];
            var direction=side==V.TradeType.Buy?TradeType.Buy:TradeType.Sell;
            var fresh=ticks[sid].LastTick;
            if(Utc(Server.TimeInUtc)-Utc(fresh.Time)>TimeSpan.FromSeconds(10)||Utc(fresh.Time)>Utc(Server.TimeInUtc))return new(false,null,"BROKER_QUOTE_STALE",Capture());
            double rounded=broker.NormalizeVolumeInUnits(volume,RoundingMode.Down);
            if(!double.IsFinite(volume)||volume<broker.VolumeInUnitsMin||volume>broker.VolumeInUnitsMax
                ||Math.Abs(rounded-volume)>broker.VolumeInUnitsStep*1e-6||!double.IsFinite(sl)||!double.IsFinite(tp)||sl<=0||tp<=0)
                return new(false,null,"BROKER_VOLUME_OR_PROTECTION_INVALID",Capture());
            double projected=Account.Margin+broker.GetEstimatedMargin(direction,volume);
            if(!double.IsFinite(projected)||Account.Equity<=0||projected>Account.Equity*.5)
                return new(false,null,"BROKER_MARGIN_OVER_50_PERCENT",Capture());
            string key=prefix+label;
            if(Positions.Any(p=>p.Label==key)||History.Any(p=>p.Label==key))
                throw new InvalidOperationException("DUPLICATE_BROKER_ORDER_ID");
            var result=ExecuteMarketOrder(direction,broker.Name,volume,key,sl,tp,comment);
            var state=Capture();
            return new(result.IsSuccessful,result.Position!=null?ToVirtual(result.Position):null,result.Error?.ToString()??"",state);
        });
    }

    private V.TradeResult BrokerModify(Host host,V.Position position,double sl,double tp)
    {
        string request=FormattableString.Invariant($"MODIFY|{position.Id}|{sl:R}|{tp:R}");
        return Transaction(host,request,()=>
        {
            var actual=Positions.FirstOrDefault(p=>p.Id==position.Id&&p.Label==prefix+position.Label);
            if(actual==null)return new(false,null,"POSITION_NOT_FOUND",Capture());
            var result=ModifyPosition(actual,sl,tp,ProtectionType.Absolute);
            return new(result.IsSuccessful,result.Position!=null?ToVirtual(result.Position):null,result.Error?.ToString()??"",Capture());
        });
    }

    private V.TradeResult BrokerClose(Host host,V.Position position)
    {
        string request="CLOSE|"+position.Id.ToString(CultureInfo.InvariantCulture);
        return Transaction(host,request,()=>
        {
            var actual=Positions.FirstOrDefault(p=>p.Id==position.Id&&p.Label==prefix+position.Label);
            if(actual==null)return new(true,position,"ALREADY_CLOSED",Capture());
            var result=ClosePosition(actual);
            return new(result.IsSuccessful,position,result.Error?.ToString()??"",Capture());
        });
    }

    private V.TradeResult Transaction(Host host,string request,Func<BrokerResult> execute)
    {
        BrokerResult result;
        if(restoring)
        {
            if(replayResults.Count==0)throw new InvalidDataException("BROKER_OUTCOME_MISSING");
            result=replayResults.Dequeue();
            if(result.Request!=request)throw new InvalidDataException("BROKER_REQUEST_REPLAY_MISMATCH");
        }
        else
        {
            journal!.Write("Claim",new{Request=request});journal.Flush();
            result=main!.Invoke(execute) with{Request=request};
            journal.Write("Result",result);journal.Flush();
        }
        cached=result.State;foreign=cached.Foreign;Sync(host,cached);engine!.BrokerReceipt(cached.Observed,cached.Quotes);
        if(result.Position!=null&&result.Success&&!request.StartsWith("MODIFY|",StringComparison.Ordinal))host.OnFillEvidence?.Invoke(host.Server.TimeInUtc,
            request.StartsWith("OPEN|",StringComparison.Ordinal)?"entry":"close");
        return new(){IsSuccessful=result.Success,Position=result.Position,Error=result.Error};
    }

    private void Fault(Exception error)
    {
        faulted=true;
        BeginInvokeOnMainThread(()=>Print("F3M_FAULT stage={0} {1}: {2}; new orders paused; broker SL/TP remain active",startupStage,error.GetType().Name,error.Message));
    }

    protected override void OnStop()
    {
        Timer.Stop();
        if(ticks.Length==3){ticks[0].Tick-=EuroTick;ticks[1].Tick-=GoldTick;ticks[2].Tick-=BitcoinTick;}
        worker?.Dispose();
        if(worker!=null)_=worker.Completion.ContinueWith(_=>{journal?.Dispose();bootstrap?.Dispose();session?.Dispose();});
    }

    private static DateTime Utc(DateTime value)=>DateTime.SpecifyKind(value,DateTimeKind.Utc);
    private static DateTime Floor(DateTime value)=>value.AddTicks(-(value.Ticks%TimeSpan.TicksPerMinute));
}

internal sealed record MarketFrame(DateTime At,Row? Eur,Row? Xau,Row? Btc);
internal sealed record MarketEvent(string Kind,DateTime Minute,DateTime Observed,MarketFrame? Frame=null,
    string? Symbol=null,double Bid=0,double Ask=0,X.ExternalSnapshot? Snapshot=null,BrokerState? State=null,double EquityPeak=0,double MaximumDrawdown=0);
internal sealed record BrokerState(double Balance,double Equity,double Margin,V.Position[] Positions,
    V.HistoricalTrade[] Closed,bool Foreign,DateTime Observed,BrokerQuote[] Quotes,double EquityPeak=0,double MaximumDrawdown=0);
internal sealed record BrokerResult(bool Success,V.Position? Position,string Error,BrokerState State,string Request="");
internal sealed record JournalHeader(int Version,long Account,string Key,string Order,string[] Symbols,
    DateTime Birth,double InitialBalance,DateTime WarmStart,string Build,BrokerContract[] Contracts);
internal sealed record BrokerContract(double PipSize,double PipValue,double TickSize,double Minimum,
    double Maximum,double Step,double LongRatio,double ShortRatio,double Leverage);
internal sealed record JournalRecord(string Kind,JsonElement Data);

internal sealed class BrokerJournal : IEngineJournal
{
    private readonly FileStream stream;
    private readonly StreamWriter writer;
    public string Path {get;}
    public bool Exists {get;}

    internal BrokerJournal(long account,string key,string order,string[] symbols)
    {
        var root=System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"RizanF3Medium");
        Directory.CreateDirectory(root);
        Path=System.IO.Path.Combine(root,$"{account}-{key}-{order}.jsonl");
        Exists=File.Exists(Path)&&new FileInfo(Path).Length>0;
        stream=new(Path,FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None);
        stream.Seek(0,SeekOrigin.End);
        writer=new(stream,new System.Text.UTF8Encoding(false),65536,true);
    }

    public IEnumerable<JournalRecord> Read()
    {
        writer.Flush();
        stream.Seek(0,SeekOrigin.Begin);
        try
        {
            using var reader=new StreamReader(stream,System.Text.Encoding.UTF8,true,65536,true);
            while(reader.ReadLine() is string line)
                yield return JsonSerializer.Deserialize<JournalRecord>(line)??throw new InvalidDataException("JOURNAL_RECORD_EMPTY");
        }
        finally{stream.Seek(0,SeekOrigin.End);}
    }

    public void Write<T>(string kind,T data)
    {
        writer.WriteLine(JsonSerializer.Serialize(new{Kind=kind,Data=data}));
        writer.Flush();stream.Flush(true);
    }

    public void Flush(){writer.Flush();stream.Flush(true);}
    public void Dispose(){writer.Dispose();stream.Dispose();}
}

internal sealed record MarketObservation(DateTime Observed,Tick[] Ticks,bool[] Open,BrokerState? State,double EquityPeak,double MaximumDrawdown);
internal sealed record BootstrapReady(DateTime Certified);
internal sealed record BootstrapChunk(int Symbol,int Count,string Gzip){
    internal static BootstrapChunk Pack(int symbol,Row[] rows){using var output=new MemoryStream();using(var gz=new GZipStream(output,CompressionLevel.Fastest,true))JsonSerializer.Serialize(gz,rows);return new(symbol,rows.Length,Convert.ToBase64String(output.ToArray()));}
    internal Row[] Unpack(){
        if(Symbol is <0 or >2||Count is <1 or >2048)throw new InvalidDataException("BOOTSTRAP_CHUNK_IDENTITY");
        using var input=new MemoryStream(Convert.FromBase64String(Gzip));using var gz=new GZipStream(input,CompressionMode.Decompress);using var output=new MemoryStream();byte[] buffer=new byte[65536];int n;
        while((n=gz.Read(buffer,0,buffer.Length))>0){if(output.Length+n>2048*1024)throw new InvalidDataException("BOOTSTRAP_CHUNK_TOO_LARGE");output.Write(buffer,0,n);}
        var rows=JsonSerializer.Deserialize<Row[]>(output.ToArray())!;if(rows.Length!=Count)throw new InvalidDataException("BOOTSTRAP_CHUNK_COUNT");return rows;
    }
}

internal sealed record StartupProgress(string Stage,DateTime Observed,string? Symbol,int Bars,DateTime? First,DateTime? Requested,double ManagedMb);
