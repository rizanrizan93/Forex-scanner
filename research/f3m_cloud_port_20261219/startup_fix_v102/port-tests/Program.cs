using System.Text.Json;
using Rizan.Portfolio;
using Rizan.CTrader;
using V=Rizan.Virtual.API;

var results=new List<object>();
void Test(string name,Action body){body();results.Add(new{name,pass=true});Console.WriteLine("PASS "+name);}
void Check(bool ok,string reason){if(!ok)throw new Exception(reason);}

Test("original_18_wallet_fixture",F3mBrokerWalletTests.Run);
Test("original_medium_40_selector_fixtures",Cp220GrowthSelector.SelfTest);
Test("original_warm_recovery_policy",Cp220GrowthSelector.WarmRecoverySelfTest);
Test("original_evidence_causality",F3mWalletEvidence.SelfTest);
Test("original_source15_chronology",F3mSource15Qualification.SelfTest);
Test("original_seed_trial_and_risk",F3mA5Tests.Run);
Test("original_caae_watermark",F3mHistoricalDailyInput.SelfTest);
Test("older_cohorts_replay_native_finances_and_promote_without_reset",()=>
{
    var primary=new DateTime(2026,1,1,0,0,0,DateTimeKind.Utc);
    var start=primary.AddYears(-2);
    var xrows=Enumerable.Range(0,733).Select(i=>new Row(start.AddDays(i).AddHours(9),2000,2010,1990,2001,.26,0,true,true)).ToArray();
    var erows=xrows.Select(r=>new Row(r.At,1.1,1.101,1.09,1.1001,.00001,0,false,false)).ToArray();
    var brows=xrows.Select(r=>new Row(r.At,40000,40010,39990,40001,20,0,false,false)).ToArray();
    var xau=new Data{Rows=xrows};var eur=new Data{Rows=erows};var btc=new Data{Rows=brows};
    var at=new DateTime(2024,1,8,9,0,0,DateTimeKind.Utc);
    var seeds=new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)};
    var path=System.IO.Path.GetTempFileName();
    try
    {
        System.IO.File.WriteAllLines(path,new[]{"timestamp,open,high,low,close,spread,roll,buy_ok,sell_ok"}
            .Concat(xrows.Select(r=>FormattableString.Invariant($"{r.At:yyyy-MM-dd HH:mm:ss}+00:00,{r.Open},{r.High},{r.Low},{r.Close},{r.Spread},0,1,1"))));
        using var boot=new NativeRecoveryBootstrap(primary,primary.AddYears(2),xau,eur,btc,
            new(new(),new()),new(new(),new()),new(new(),new()),new(),seeds,path);
        boot.Replay(xau,eur,btc);boot.RequireComplete();
        Check(boot.Older.Count==6,"Recovery did not instantiate six older native wallets");
        var balances=new List<double>();
        foreach(var arm in boot.Older)
            arm.Scope.Run(()=>
            {
                var state=arm.Wallet.BrokerWalletSnapshot();
                if(arm.Address.Mode=="I")
                {
                    Check(state.Closed>0&&state.Balance!=100,"Older cohort substituted a starting balance for actual native trades");
                    balances.Add(state.Balance);
                }
            });
        Check(balances.Distinct().Count()==2,"Normal/stress older wallets lost independent cost state");
        var coordinator=new BrokerNativeEngine(primary,boot.Daily,100,_=>{},recovery:boot);
        Check(coordinator.ActiveShadowWallets==24,"Older financial wallets did not reach the broker coordinator");
        var quote=new F3mBrokerWalletQuote(primary,1.1,1.1001);
        coordinator.Open(new(primary,primary,null,quote,null),Array.Empty<SeedPoint>());
        coordinator.Close(primary.AddMinutes(1));
        var anniversary=primary.AddYears(1);
        boot.Daily.Advance(anniversary);
        coordinator.Open(new(anniversary,anniversary,null,quote with{At=anniversary},null),Array.Empty<SeedPoint>());
        Check(coordinator.ActiveShadowWallets==42,"Anniversary wallets were not born at the declared boundary");
        coordinator.Close(anniversary.AddMinutes(1));
    }
    finally{System.IO.File.Delete(path);}
});
Test("recovery_cohort_membership_matches_frozen_2023_2024_2026",()=>
{
    var history=new DateTime(2012,1,1,0,0,0,DateTimeKind.Utc);
    var cutoff=new DateTime(2026,10,9,20,59,0,DateTimeKind.Utc);
    foreach(var year in new[]{2023,2024,2026})
    {
        var primary=new DateTime(year,1,1,0,0,0,DateTimeKind.Utc);
        var plan=RecoveryCohortPlan.Build(primary,history,cutoff);
        Check(plan.Length==(year==2026?24:42),"Cohort count differs from the frozen reference");
        Check(plan.Count(a=>a.Role=="older")==6&&plan.Where(a=>a.Role=="older").All(a=>a.Birth==primary.AddYears(-2)&&a.Capital==100),"Older cohort differs");
        Check(plan.Count(a=>a.Role=="primary")==18,"Primary cohort grid differs");
        Check(plan.Distinct().Count()==plan.Length,"Duplicate cohort identity");
        bool rejected=false;
        try{RecoveryCohortPlan.RequireCompleteBootstrap(plan,Array.Empty<(RecoveryCohortPlan.Address,DateTime)>(),primary);}
        catch(InvalidOperationException){rejected=true;}
        Check(rejected,"Absent historical financial wallets were accepted as warm-start evidence");
        RecoveryCohortPlan.RequireCompleteBootstrap(plan,plan.Where(a=>a.Role=="older").Select(a=>(a,primary)),primary);
    }
});
Test("closed_daily_import_matches_minute_aggregation_and_rejects_partial",()=>
{
    var start=new DateTime(2020,1,1,0,0,0,DateTimeKind.Utc);
    var fromMinutes=new F3mDailyFeed(start);var fromDays=new F3mDailyFeed(start);
    for(int i=0;i<800;i++)
    {
        var day=start.AddDays(i);
        double high=2000+i*.1,close=high-5;
        fromMinutes.Ingest(day.AddHours(23).AddMinutes(59),high,close,day.AddDays(1));
        fromDays.ImportClosedDay(new(day,high,close),day.AddDays(1));
    }
    Check(fromDays.Bars.SequenceEqual(fromMinutes.Bars)&&fromDays.Watermark==fromMinutes.Watermark,"Daily import changed CAAE history");
    bool rejected=false;
    try{fromDays.ImportClosedDay(new(start.AddDays(800),2100,2090),start.AddDays(800).AddHours(12));}
    catch(ArgumentException){rejected=true;}
    Check(rejected,"Partial day was imported as complete");
});

Test("observed_quote_seed_open_close_and_gap_chronology",()=>
{
    var at=new DateTime(2026,1,5,0,0,0,DateTimeKind.Utc);
    var feed=new F3mDailyFeed(at.Date);
    var signals=new BrokerNativeSignals(feed);
    for(int i=0;i<4000;i++)
    {
        var minute=at.AddMinutes(i);
        double e=1.1+Math.Sin(i/31d)*.003,x=2000+Math.Sin(i/37d)*15;
        var eur=new Row(minute,e,e+.0003,e-.0002,e+.0001,.0001,0,false,false);
        var xau=new Row(minute,x,x+1.5,x-1,x+.5,.26,0,false,false);
        signals.Warm(minute,eur,xau,null);
    }
    Check(feed.Watermark==at.AddMinutes(4000),"Observed source clock did not advance");
    Check(signals.PreviousXau!.Value.At==at.AddMinutes(3999),"Previous close was not retained");
});

Test("streaming_router_matches_original_selection",()=>
{
    var start=new DateTime(2025,1,1,0,0,0,DateTimeKind.Utc);
    var rows=Enumerable.Range(0,180*48).Select(i=>
    {
        double p=200+Math.Sin(i/53d)*8+i*.002;
        return new Row(start.AddMinutes(i*30),p,p+1.5,p-1.4,p+.2,.26,0,false,false);
    }).ToArray();
    foreach(bool btc in new[]{false,true})
    {
        var candidates=Enumerable.Range(2,rows.Length-3).Where(i=>i%13==0)
            .SelectMany(i=>new[]{"A","B"}.Select((origin,n)=>
                new ResearchShadowRouter.Candidate(rows[i].At,origin,(i+n)%2==0?1:-1,2+n,1.5,3,240)))
            .ToList();
        var context=new NativeArmContext("router-"+btc,new Dictionary<string,string?>
        { ["RESEARCH_SHADOW_ROUTER"]="1",["RESEARCH_F3M_ROUTER_STREAM"]="1"});
        context.Run(()=>
        {
            var reference=ResearchShadowRouter.Select(new Data{Rows=rows},candidates,btc);
            var live=new ResearchShadowRouter.BrokerStream(btc);
            var selected=new List<ResearchShadowRouter.Candidate>();
            var byTime=candidates.GroupBy(c=>c.At).ToDictionary(g=>g.Key,g=>g.ToArray());
            foreach(var row in rows)
            {
                var winner=live.Open(row,byTime.GetValueOrDefault(row.At)??Array.Empty<ResearchShadowRouter.Candidate>());
                if(winner!=null)selected.Add(winner);
                live.Close(row);
            }
            Check(reference.SequenceEqual(selected),"Live router selected a different family/side/time");
        });
    }
});

Test("actual_primary_uses_broker_callbacks_only",()=>
{
    var at=new DateTime(2026,1,5,9,0,0,DateTimeKind.Utc);
    int submitted=0,protectedCount=0,closed=0;
    double balance=100;
    var feed=new F3mDailyFeed(at.Date);
    var coordinator=new BrokerNativeEngine(at.Date,feed,balance,host=>
    {
        host.BrokerMark=()=>
        {
            host.Account.Balance=balance;
            host.Account.Equity=balance+host.Positions.Sum(p=>(p.TradeType==V.TradeType.Buy?1:-1)*p.VolumeInUnits*
                ((p.TradeType==V.TradeType.Buy?host.Symbols.GetSymbol(p.SymbolName).Bid:host.Symbols.GetSymbol(p.SymbolName).Ask)-p.EntryPrice));
            host.Account.Margin=host.Positions.Sum(p=>host.Symbols.GetSymbol(p.SymbolName).GetEstimatedMargin(p.TradeType,p.VolumeInUnits));
        };
        host.BrokerOpen=(side,symbol,volume,label,sl,tp,comment)=>
        {
            submitted++;
            var s=host.Symbols.GetSymbol(symbol);int sign=side==V.TradeType.Buy?1:-1;
            var p=new V.Position{Id=7000+submitted,SymbolName=symbol,Label=label,TradeType=side,
                VolumeInUnits=volume,EntryPrice=side==V.TradeType.Buy?s.Ask:s.Bid,
                StopLoss=(side==V.TradeType.Buy?s.Ask:s.Bid)-sign*sl*s.PipSize,
                TakeProfit=(side==V.TradeType.Buy?s.Ask:s.Bid)+sign*tp*s.PipSize,EntryTime=at};
            host.Positions.Add(p);host.Mark();return new(){Position=p};
        };
        host.BrokerModify=(p,sl,tp)=>{protectedCount++;p.StopLoss=sl;p.TakeProfit=tp;return new(){Position=p};};
        host.BrokerClose=p=>
        {
            closed++;
            var s=host.Symbols.GetSymbol(p.SymbolName);
            double pnl=(p.TradeType==V.TradeType.Buy?1:-1)*p.VolumeInUnits*
                ((p.TradeType==V.TradeType.Buy?s.Bid:s.Ask)-p.EntryPrice);
            balance+=pnl;host.Positions.Remove(p);
            host.History.Add(new(){PositionId=p.Id,Label=p.Label,SymbolName=p.SymbolName,EntryTime=p.EntryTime,
                ClosingTime=at.AddSeconds(2),VolumeInUnits=p.VolumeInUnits,NetProfit=pnl});
            host.Mark();return new(){Position=p};
        };
    });
    var quote=new F3mBrokerWalletQuote(at,1.1,1.1001);
    var seed=new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995);
    coordinator.Open(new(at,at,null,quote,null),new[]{seed});
    Check(submitted==1,"Primary order did not reach broker callback");
    Check(protectedCount==1,"Primary protection did not reach broker callback");
    Check(coordinator.PrimaryHost.Positions.Single().Id==7001,"Simulated fill replaced actual broker identity");
    coordinator.Tick("EURUSD",at.AddSeconds(2),1.095,1.0951);
    Check(closed==1&&coordinator.PrimaryHost.Positions.Count==0,"Primary close did not reach broker callback");
    Check(coordinator.PrimaryHost.Account.Balance==balance&&balance<100,"Actual broker settlement did not reach main wallet");
    coordinator.Close(at.AddMinutes(1).AddMilliseconds(100));
    var later=at.AddMinutes(1);
    coordinator.Open(new(later,later.AddMilliseconds(200),null,quote with{At=later},null),Array.Empty<SeedPoint>());
    coordinator.Close(later.AddMinutes(1));
});

Test("journal_roundtrip_and_exclusive_writer",()=>
{
    string key="Test"+Guid.NewGuid().ToString("N").Substring(0,8);
    string path;
    using(var j=new BrokerJournal(1,key,"No",new[]{"EURUSD","XAUUSD","BTCUSD"}))
    {
        path=j.Path;
        var at=new DateTime(2026,1,5,9,0,0,DateTimeKind.Utc);
        var frame=new MarketFrame(at,new(at,1.1,1.2,1,1.15,.0001,0,false,false),null,null);
        j.Write("Warm",frame);
        Check(j.Read().Single().Data.Deserialize<MarketFrame>()==frame,"Journal changed price or timestamp");
        bool rejected=false;
        try{using var collision=new BrokerJournal(1,key,"No",Array.Empty<string>());}
        catch(IOException){rejected=true;}
        Check(rejected,"Concurrent instance acquired same journal");
    }
    System.IO.File.Delete(path);
});

Test("cloud_entrypoint_requires_no_elevated_access",()=>
{
    var attribute=typeof(Rizan.CTrader.RizanF3Medium).GetCustomAttributesData()
        .Single(a=>a.AttributeType.FullName=="cAlgo.API.RobotAttribute");
    var permission=attribute.NamedArguments.Single(a=>a.MemberName=="AccessRights").TypedValue.Value;
    Check(Convert.ToInt32(permission)==0,"Cloud cBot incorrectly requests elevated access");
});

Test("default_order_no_and_no_live_account_block",()=>
{
    var property=typeof(Rizan.CTrader.RizanF3Medium).GetProperty("Order")!;
    var attr=property.GetCustomAttributesData().Single(a=>a.AttributeType.Name=="ParameterAttribute");
    var defaultValue=attr.NamedArguments.Single(a=>a.MemberName=="DefaultValue").TypedValue;
    Check(Convert.ToInt32(defaultValue.Value)==0,"Order default is not No");
    // The SDK build is compiled against the same Robot type used by cTrader.
    Check(typeof(Rizan.CTrader.RizanF3Medium).BaseType!.FullName=="cAlgo.API.Robot","Incorrect SDK robot base");
});

Test("observed_two_second_paper_fill_and_no_clock_rewind",()=>{
    var at=new DateTime(2026,1,5,9,0,0,DateTimeKind.Utc);var daily=new F3mDailyFeed(at.Date);daily.Advance(at);
    var engine=new BrokerNativeEngine(at.Date,daily,100,_=>{});
    engine.InstallObservedLatency((id,after,due)=>new[]{new PaperMarketFrame(due,new[]{new BrokerQuote("EURUSD",due,1.1002,1.1003)})},true);
    var quote=new F3mBrokerWalletQuote(at,1.1,1.1001);
    engine.Open(new(at,at,null,quote,null),new[]{new SeedPoint(at,0,1,1+(1010<<8),.001,1.0995)});
    var p=engine.PrimaryHost.Positions.Single();
    Check(p.EntryTime==at.AddSeconds(2),"Paper fill ignored native latency");
    Check(Math.Abs(p.EntryPrice-1.10031)<1e-12,"Paper fill used the opening or a future OHLC price");
    engine.Tick("EURUSD",at.AddSeconds(1),1.099,1.0991);
    Check(engine.PrimaryClock==at.AddSeconds(2),"Queued quote rewound primary clock");
    engine.Close(at.AddMinutes(1));
});
Test("utc_snapshot_offsets_and_missing_zone_rejection",()=>{
    var options=CausalSnapshotJson.Options;
    var at=JsonSerializer.Deserialize<DateTime>("\"2026-12-20T12:00:00+07:00\"",options);
    Check(at.Kind==DateTimeKind.Utc&&at.Hour==5,"Explicit offset was not converted to UTC");
    bool rejected=false;try{JsonSerializer.Deserialize<DateTime>("\"2026-12-20T12:00:00\"",options);}catch(JsonException){rejected=true;}
    Check(rejected,"Snapshot accepted a timestamp without a zone");
});
Test("actual_equity_floating_dd_includes_open_losses_and_survives_restore",()=>{
    var d=new EquityDrawdownTracker();foreach(var eq in new[]{100d,130d,78d,110d})d.Observe(eq);
    Check(Math.Abs(d.Maximum-.4)<1e-12,"Open equity loss missing from DD");
    var resumed=new EquityDrawdownTracker();resumed.Restore(d.Peak,d.Maximum);resumed.Observe(65);
    Check(Math.Abs(resumed.Maximum-.5)<1e-12&&resumed.Peak==130,"Restart reset account floating DD");
});
Test("bootstrap_chunks_preserve_native_rows_and_funding_boundary",()=>{
    var at=new DateTime(2026,1,7,21,59,0,DateTimeKind.Utc);
    var rows=new[]{new Row(at,2000,2005,1995,2001,.26,6001,true,false)};
    var chunk=BootstrapChunk.Pack(1,rows);
    Check(chunk.Unpack().SequenceEqual(rows),"Compressed bootstrap changed source rows");
    Check(HistoricalMetadata.RollCounter(at.AddMinutes(1))-HistoricalMetadata.RollCounter(at)==3,"Wednesday NY funding did not add three days");
});
Test("worker_serialization_and_main_thread_gate",()=>{
    using var cancel=new CancellationTokenSource();var mainQueue=new System.Collections.Concurrent.ConcurrentQueue<Action>();
    var gate=new MainThreadGate(mainQueue.Enqueue,cancel.Token);int value=0;
    var task=Task.Run(()=>gate.Invoke(()=>{value=17;return 23;}));
    var until=DateTime.UtcNow.AddSeconds(5);while(!task.IsCompleted&&DateTime.UtcNow<until){if(mainQueue.TryDequeue(out var job))job();else Thread.Yield();}
    Check(task.IsCompleted&&task.Result==23&&value==17,"Main-thread callback deadlocked");
    cancel.Cancel();bool rejected=false;try{gate.Invoke(()=>1);}catch(OperationCanceledException){rejected=true;}Check(rejected,"Stopped worker dispatched a broker call");
    Exception? error=null;int count=0;using var worker=new EngineWorker(e=>error=e);
    var done=new ManualResetEventSlim();for(int i=0;i<50;i++)worker.Post(()=>count++);worker.Post(done.Set);
    Check(done.Wait(TimeSpan.FromSeconds(5))&&count==50&&error==null,"Worker lost or reordered work");
});

Test("history_async_callback_wait_keeps_main_dispatch_and_heartbeat_alive",()=>{
    using var cancel=new CancellationTokenSource();var queue=new System.Collections.Concurrent.ConcurrentQueue<Action>();
    Action<int>? complete=null;int pulses=0;bool mainResponsive=false;
    var task=Task.Run(()=>AsyncSdkOperation.Wait<int>(queue.Enqueue,callback=>complete=callback,cancel.Token,()=>Interlocked.Increment(ref pulses),TimeSpan.FromMilliseconds(5)));
    var end=DateTime.UtcNow.AddSeconds(5);bool added=false;
    while(!task.IsCompleted&&DateTime.UtcNow<end){
        if(queue.TryDequeue(out var job))job();
        if(complete!=null&&!added){added=true;queue.Enqueue(()=>mainResponsive=true);}
        if(complete!=null&&Volatile.Read(ref pulses)>=3)complete(250);
        Thread.Yield();
    }
    Check(task.IsCompleted&&task.Result==250&&pulses>=3&&mainResponsive,"History request blocked the main dispatcher or lease heartbeat");
});
Test("history_async_wait_cancels_and_preserves_sdk_errors",()=>{
    using var cancel=new CancellationTokenSource();var started=new ManualResetEventSlim();
    var pending=Task.Run(()=>AsyncSdkOperation.Wait<int>(action=>action(),callback=>started.Set(),cancel.Token,()=>{},TimeSpan.FromMilliseconds(5)));
    Check(started.Wait(TimeSpan.FromSeconds(5)),"History callback request did not start");cancel.Cancel();
    bool canceled=false;try{pending.GetAwaiter().GetResult();}catch(OperationCanceledException){canceled=true;}Check(canceled,"Stop left a blocked history waiter");
    bool failed=false;try{AsyncSdkOperation.Wait<int>(action=>action(),callback=>throw new InvalidOperationException("SDK_HISTORY_ERROR"),CancellationToken.None,()=>{});}catch(InvalidOperationException e)when(e.Message=="SDK_HISTORY_ERROR"){failed=true;}
    Check(failed,"SDK history failure was hidden");
});

var output=System.IO.Path.GetFullPath(args.Length>0?args[0]:"PORT_TEST_RESULTS.json");
System.IO.File.WriteAllText(output,JsonSerializer.Serialize(new{classification="SYNTHETIC_PORT_INTEGRATION_TESTS",
    liveBrokerTested=false,historicalFinancialParity=false,results},new JsonSerializerOptions{WriteIndented=true}));
Console.WriteLine("ALL PORT TEST GROUPS PASSED "+results.Count);
