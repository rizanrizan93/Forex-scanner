using System.Text.Json;
using Rizan.CTrader;
using Rizan.Portfolio;
using X=Rizan.Portfolio.Xau;
using E=Rizan.Portfolio.Eur;

// Isolated broker-frame shadow with disabled archived researchers and no
// external execution/latency callback. This is not a live primary snapshot.
sealed partial class Simulation
{
    // Set only by historical promotion or the isolated reconstructed recovery scope.
    bool promotedHistoricalWallet;
    internal void InitializePromotedCheckpointTarget(DateTime cutoff){
        InitializeBrokerShadow(cutoff);
        if(growthSelector.Enabled||portfolioSelector.Enabled||walletEvidence==null)throw new InvalidDataException("PAPER_PROMOTION_SCOPE");
        promotedHistoricalWallet=true;
    }
    // Historical OHLC is never read by a promoted wallet during broker frames;
    // it has no adaptive selector and its latency callback is absent here.
    Row[] PaperPriorBtc()=>promotedHistoricalWallet?Array.Empty<Row>():bd.Rows.ToArray();
    internal sealed record PaperScalars(DateTime Clock,DateTime LastDataAt,DateTime Certified,DateTime LastTick,DateTime End,
        int LastProgressMonth,long InputSteps,long MarketEvents,long RequestsWithDelay,long Synthetic,long AckWait,long MovingAck,
        int HistoryCursor,int LastYear,int NextDepositYear,double Units,double NavPeak,double NavDD,double MinimumEquity,
        double LastCash,double Peak,double DD,double ClosedPeak,double ClosedDD,double MaxMargin,double MaxRisk,int Overlap,
        int MissingActive,DateTime? First1000,bool EarlyGraduated);
    internal sealed record PaperRisk(int Year,double Peak,double DD);
    internal sealed record PaperBtcGroup(long Key,long[] ReceiptIds);
    internal sealed record PaperXSignal(DateTime At,X.Signal Signal,double Fast,double Slow);
    internal sealed record PaperESignal(DateTime At,E.Signal Signal,double Fast,double Slow);
    internal sealed record PaperSimulationCheckpoint(int Version,string WalletId,string ScenarioJson,string ProfileJson,DateTime Boundary,
        DateTime Cutoff,PaperScalars Cursor,F3mPaperWalletCheckpoint.Checkpoint Wallet,Leg.PaperCheckpoint[] Legs,
        BtcEngine.PaperCheckpoint? Btc,SeedController.PaperCheckpoint Seed,ReplayDiagnostics.PaperCheckpoint Diagnostics,
        RizanPortfolio.PaperAdmission Admission,ReplaySizing.Checkpoint Sizing,EarlyRiskPolicy.Checkpoint EarlyRisk,
        ResearchXau.PaperCheckpoint XauRegistry,Trade[] Trades,CashFlow[] Flows,JsonElement[] Curve,JsonElement[] CashEvents,
        JsonElement[] Errors,string[] SeenErrors,string[] Recorded,long[] BtcClosed,long[] BtcRecorded,long[] PendingBtcGroups,
        PaperBtcGroup[] BtcGroups,Dictionary<int,DateTime> BtcFunding,Dictionary<int,double> YearBalances,
        PaperRisk[] YearRisk,PaperRisk[] YearNavRisk,PaperXSignal[] XauTape,PaperESignal[] EurTape,
        Dictionary<DateTime,int> XauConfirmations,Dictionary<DateTime,int> EurConfirmations,
        Dictionary<DateTime,BtcSignal> BtcTape,Row[] BtcPriorRows,bool BoundEvidence,Cp220GrowthSelector.Checkpoint? Selector,bool PromotedHistorical,string? ReceiptWalletId);

    // Primary snapshot is allowed only inside a recognized, fenced broker
    // callback binding and against an independently certified observation.
    internal PaperSimulationCheckpoint ExportObservedPrimary(string id,DateTime boundary,
        F3mBrokerRecoveryAnchor.State anchor,F3mBrokerRecoveryAnchor.Prefix expected,F3mPrimaryRecoveryBinding binding)
    {
        _=F3mBrokerRecoveryAnchor.Validate(anchor,expected);
        if(anchor.Broker.Foreign||boundary!=(expected.ObservedThrough??expected.Boundary)||walletEvidence!=null||host.BeforeMarketFill!=null)
            throw new InvalidDataException("PRIMARY_CHECKPOINT_SCOPE");
        return binding.Fenced(host,()=>{
            RequirePaperSimulation(coordinator:true);
            return ExportPaperSimulationCore(id,boundary,null,anchor);
        });
    }
    internal void ImportObservedPrimary(PaperSimulationCheckpoint state,string id,DateTime boundary,
        F3mBrokerRecoveryAnchor.State anchor,F3mBrokerRecoveryAnchor.Prefix expected,F3mPrimaryRecoveryBinding binding)
    {
        _=F3mBrokerRecoveryAnchor.Validate(anchor,expected);
        if(anchor.Broker.Foreign||boundary!=(expected.ObservedThrough??expected.Boundary)||walletEvidence!=null||host.BeforeMarketFill!=null||
           state==null||state.ReceiptWalletId!=null||!state.Wallet.BrokerObserved)
            throw new InvalidDataException("PRIMARY_CHECKPOINT_SCOPE");
        binding.Fenced(host,()=>{
            RequirePaperSimulation(coordinator:true);
            ImportPaperSimulationCore(state,id,boundary,anchor);return true;
        });
    }
    static JsonElement[] AuditRows(IEnumerable<object> x)=>x.Select(v=>JsonSerializer.SerializeToElement(v)).ToArray();
    static PaperRisk[] RiskRows(Dictionary<int,(double Peak,double DD)> x)=>x.OrderBy(p=>p.Key).Select(p=>new PaperRisk(p.Key,p.Value.Peak,p.Value.DD)).ToArray();
    void RequirePaperSimulation(bool coordinator){
        RequireBrokerShadow();
        // The production primary, dynamic broker margin and observed-delay path
        // are intentionally rejected until separately reconciled.
        if(brokerMinute.HasValue||host.Account.IsLive||host.BrokerOpen!=null||host.BrokerClose!=null||
           host.BrokerModify!=null||host.BrokerMark!=null||host.PendingOrders.Count!=0||
           (!coordinator&&(walletEvidence!=null||host.OnFillEvidence!=null||growthSelector.Enabled))||
           (walletEvidence!=null)!=(host.OnFillEvidence!=null)||portfolioSelector.Enabled||
           addon.Enabled||AdaptiveGrowthBrain.Enabled||AdaptiveGrowthBrain.HybridEnabled||AdaptiveGrowthBrain.DonorEnabled||
           AdaptiveGrowthBrain.ReferenceEnabled||V3NativeAudit.Enabled||Cp220Execution.Enabled||MacroDirection.Enabled||
           nativeEurGrowth||(!promotedHistoricalWallet&&(xd.Rows.Length!=0||ed.Rows.Length!=0))||
           promotedHistoricalWallet&&(!coordinator||growthSelector.Enabled||walletEvidence==null)||
           BtcResearchFilter.RsiMax<100||BtcResearchFilter.EfficiencyMin>.2||BtcResearchFilter.SellRsiMin>30||
           Summary!=null)throw new InvalidDataException("PAPER_SIM_UNSUPPORTED_SCOPE");
    }
    internal PaperSimulationCheckpoint ExportPaperSimulation(string id,DateTime boundary,bool coordinator=false){
        RequirePaperSimulation(coordinator);
        var receiptId=CheckpointReceiptBinding();
        if(receiptId!=null&&receiptId!=id)throw new InvalidDataException("PAPER_SIM_RECEIPT_WALLET");
        var callback=host.BeforeMarketFill;
        host.BeforeMarketFill=null;
        try{return ExportPaperSimulationCore(id,boundary,receiptId);}
        finally{host.BeforeMarketFill=callback;}
    }
    PaperSimulationCheckpoint ExportPaperSimulationCore(string id,DateTime boundary,string? receiptId,F3mBrokerRecoveryAnchor.State? anchor=null){
        if(boundary.Kind!=DateTimeKind.Utc||boundary!=brokerCertified||_lastDataAt==default||
           _clock>boundary||host.Server.TimeInUtc!=_clock||historyCursor>host.History.Count)
            throw new InvalidDataException("PAPER_SIM_BOUNDARY");
        var scalars=new PaperScalars(_clock,_lastDataAt,brokerCertified,lastBrokerTick,end,_lastProgressMonth,_inputSteps,
           BrokerMarketEvents,BrokerRequestsWithDelay,SyntheticSeconds,AckWaitingSeconds,MovingQuotesWhileAckPending,
           historyCursor,lastYear,nextDepositYear,units,navPeak,navDD,minimumEquity,lastCash,peak,dd,closedPeak,closedDd,maxMargin,maxRisk,
           overlap,missingActive,first1000,earlyGraduated);
        return new(1,id,JsonSerializer.Serialize(cfg),JsonSerializer.Serialize(RP.C),boundary,historicalCutoff,scalars,
           F3mPaperWalletCheckpoint.Export(host,id,boundary,anchor),legs.Select(l=>l.ExportPaperCheckpoint(_clock)).ToArray(),
           host.Btc?.ExportPaperCheckpoint(_clock),seed.ExportPaperCheckpoint(_clock),diagnostics.ExportPaperCheckpoint(),
           host.ExportPaperAdmission(),ReplaySizing.ExportCheckpoint(),EarlyRiskPolicy.ExportCheckpoint(),ResearchXau.ExportPaperCheckpoint(),
           trades.ToArray(),cashFlows.ToArray(),AuditRows(curve),AuditRows(cashEvents),AuditRows(errors),
           seenErrors.OrderBy(x=>x,StringComparer.Ordinal).ToArray(),recorded.OrderBy(x=>x,StringComparer.Ordinal).ToArray(),
           btcClosed.OrderBy(x=>x).ToArray(),btcRecorded.OrderBy(x=>x).ToArray(),pendingBtcGroups.ToArray(),
           btcGroups.Select(g=>new PaperBtcGroup(g.Key,g.Value.Select(h=>h.PositionId).ToArray())).ToArray(),
           new(btcFunding),new(yearBalances),RiskRows(yearRisk),RiskRows(yearNavRisk),
           xt.Signals.Select(x=>new PaperXSignal(x.Key,(X.Signal)x.Value.Signal,x.Value.Fast,x.Value.Slow)).ToArray(),
           et.Signals.Select(x=>new PaperESignal(x.Key,(E.Signal)x.Value.Signal,x.Value.Fast,x.Value.Slow)).ToArray(),
           new(xt.Confirmations),new(et.Confirmations),new(bt),PaperPriorBtc(),walletEvidence!=null,growthSelector.Enabled?growthSelector.ExportCheckpoint():null,promotedHistoricalWallet,receiptId);
    }
    internal void ImportPaperSimulation(PaperSimulationCheckpoint c,string id,DateTime boundary,bool coordinator=false){
        RequirePaperSimulation(coordinator);
        var receiptId=CheckpointReceiptBinding();
        if(c==null||c.ReceiptWalletId!=receiptId||receiptId!=null&&receiptId!=id)throw new InvalidDataException("PAPER_SIM_RECEIPT_WALLET");
        var callback=host.BeforeMarketFill;
        host.BeforeMarketFill=null;
        try{ImportPaperSimulationCore(c,id,boundary);}
        finally{host.BeforeMarketFill=callback;}
    }
    void ImportPaperSimulationCore(PaperSimulationCheckpoint c,string id,DateTime boundary,F3mBrokerRecoveryAnchor.State? anchor=null){
        if(c==null||c.Version!=1||id!=c.WalletId||boundary!=c.Boundary||boundary.Kind!=DateTimeKind.Utc||
           c.ScenarioJson!=JsonSerializer.Serialize(cfg)||c.ProfileJson!=JsonSerializer.Serialize(RP.C)||c.Cutoff!=historicalCutoff||c.PromotedHistorical!=promotedHistoricalWallet||c.BoundEvidence!=(walletEvidence!=null)||(c.Selector!=null)!=growthSelector.Enabled||
           _clock!=default||_lastDataAt!=default||_inputSteps!=0||trades.Count!=0||host.Positions.Count!=0||host.History.Count!=0||
           c.Legs==null||!c.Legs.Select(x=>x.Symbol).SequenceEqual(legs.Select(x=>x.Symbol))||(c.Btc==null)!=(host.Btc==null))
            throw new InvalidDataException("PAPER_SIM_IDENTITY");
        var p=c.Cursor;
        if(p==null||p.Clock.Kind!=DateTimeKind.Utc||p.Clock>boundary||p.Certified!=boundary||p.LastDataAt>=boundary||
           p.LastTick>p.Clock||p.End>boundary||p.InputSteps<=0||p.HistoryCursor<0||p.HistoryCursor>c.Wallet.Closed.Length||
           p.Overlap<0||p.MissingActive<0||!new[]{p.Units,p.NavPeak,p.NavDD,p.MinimumEquity,p.LastCash,p.Peak,p.DD,p.ClosedPeak,p.ClosedDD,p.MaxMargin,p.MaxRisk}.All(double.IsFinite)||
           p.Units<=0||p.Peak<=0||p.NavPeak<=0||p.ClosedPeak<=0||c.Wallet.Clock!=p.Clock||
           !c.BtcPriorRows.SequenceEqual(PaperPriorBtc())||
           c.Trades.Any(t=>t.Exit>boundary||t.Entry>t.Exit)||c.Flows.Any(f=>f.At>boundary)||
           c.BtcFunding.Values.Any(t=>t>boundary)||c.BtcTape.Any(x=>x.Key>boundary||x.Value.At!=x.Key)||
           c.XauTape.Any(x=>x.At>boundary||x.Signal.AtUtc!=x.At)||c.EurTape.Any(x=>x.At>boundary||x.Signal.AtUtc!=x.At))
            throw new InvalidDataException("PAPER_SIM_CURSOR");
        // The caller must discard this fresh wallet on any rejected import.
        // It is never promoted to a live engine or re-authorized by this method.
        try{
            F3mPaperWalletCheckpoint.Import(host,c.Wallet,id,boundary,anchor);
            foreach(var pair in legs.Zip(c.Legs))pair.First.ImportPaperCheckpoint(pair.Second,p.Clock);
            if(c.Btc!=null)host.Btc!.ImportPaperCheckpoint(c.Btc,p.Clock);
            seed.ImportPaperCheckpoint(c.Seed,p.Clock);
            diagnostics.ImportPaperCheckpoint(c.Diagnostics,boundary);host.ImportPaperAdmission(c.Admission);
            ReplaySizing.ImportCheckpoint(c.Sizing,boundary);EarlyRiskPolicy.ImportCheckpoint(c.EarlyRisk,boundary);
            ResearchXau.ImportPaperCheckpoint(c.XauRegistry,boundary);
            if(c.Selector!=null)growthSelector.ImportCheckpoint(c.Selector,boundary);
            _clock=p.Clock;_lastDataAt=p.LastDataAt;brokerCertified=p.Certified;lastBrokerTick=p.LastTick;end=p.End;
            _lastProgressMonth=p.LastProgressMonth;_inputSteps=p.InputSteps;BrokerMarketEvents=p.MarketEvents;BrokerRequestsWithDelay=p.RequestsWithDelay;
            SyntheticSeconds=p.Synthetic;AckWaitingSeconds=p.AckWait;MovingQuotesWhileAckPending=p.MovingAck;historyCursor=p.HistoryCursor;
            lastYear=p.LastYear;nextDepositYear=p.NextDepositYear;units=p.Units;navPeak=p.NavPeak;navDD=p.NavDD;minimumEquity=p.MinimumEquity;
            lastCash=p.LastCash;peak=p.Peak;dd=p.DD;closedPeak=p.ClosedPeak;closedDd=p.ClosedDD;maxMargin=p.MaxMargin;maxRisk=p.MaxRisk;
            overlap=p.Overlap;missingActive=p.MissingActive;first1000=p.First1000;earlyGraduated=p.EarlyGraduated;
            trades.AddRange(c.Trades);cashFlows.AddRange(c.Flows);curve.AddRange(c.Curve.Cast<object>());cashEvents.AddRange(c.CashEvents.Cast<object>());
            errors.AddRange(c.Errors.Cast<object>());seenErrors.UnionWith(c.SeenErrors);recorded.UnionWith(c.Recorded);
            btcClosed.UnionWith(c.BtcClosed);btcRecorded.UnionWith(c.BtcRecorded);pendingBtcGroups.AddRange(c.PendingBtcGroups);
            var history=host.History.ToDictionary(h=>h.PositionId);
            foreach(var group in c.BtcGroups){
                var entries=group.ReceiptIds.Select(receiptId=>history[receiptId]).ToList();
                if(entries.Any(h=>h.SymbolName!="BTCUSD"||long.Parse(h.Label.Split('|')[1])!=group.Key))throw new InvalidDataException("PAPER_SIM_BTC_GROUP");
                btcGroups.Add(group.Key,entries);
            }
            foreach(var f in c.BtcFunding)btcFunding.Add(f.Key,f.Value);
            foreach(var y in c.YearBalances)yearBalances.Add(y.Key,y.Value);
            foreach(var y in c.YearRisk)yearRisk.Add(y.Year,(y.Peak,y.DD));
            foreach(var y in c.YearNavRisk)yearNavRisk.Add(y.Year,(y.Peak,y.DD));
            xt.Signals.Clear();foreach(var x in c.XauTape)xt.Signals.Add(x.At,new(x.Signal,x.Fast,x.Slow));
            et.Signals.Clear();foreach(var x in c.EurTape)et.Signals.Add(x.At,new(x.Signal,x.Fast,x.Slow));
            xt.Confirmations.Clear();foreach(var x in c.XauConfirmations)xt.Confirmations.Add(x.Key,x.Value);
            et.Confirmations.Clear();foreach(var x in c.EurConfirmations)et.Confirmations.Add(x.Key,x.Value);
            bt.Clear();foreach(var x in c.BtcTape)bt.Add(x.Key,x.Value);
        }catch{lifecycle=Lifecycle.Faulted;throw;}
    }
}
