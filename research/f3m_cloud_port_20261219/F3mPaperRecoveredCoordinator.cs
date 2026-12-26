using System.Text.Json;
using Rizan.Portfolio;

// Isolated actual coordinator checkpoint including promoted native cohorts.
// No broker transport, external margin callback or observed latency.
internal sealed partial class BrokerNativeEngine
{
    internal sealed record ShadowAddress(RecoveryCohortPlan.Address Address,bool Recovered);
    internal sealed record IsolatedCoordinatorCheckpoint(int Version,DateTime Birth,DateTime Boundary,
        double InitialPrimary,string Mode,F3mDailyFeed.Checkpoint Daily,F3mWalletEvidence.Checkpoint Evidence,
        Row[] LatestBtc,Simulation.PaperSimulationCheckpoint Primary,Simulation.PaperSimulationCheckpoint[] Shadows,
        ShadowAddress[] Addresses,RecoveryCohortPlan.Address[] PendingCohorts);
    static string ShadowId(ShadowAddress a)=>a.Recovered?
        $"recovery-{a.Address.Birth.Ticks}-{a.Address.Mode}-{a.Address.Capital}-{a.Address.Cost}":
        $"{a.Address.Birth.Ticks}-{a.Address.Mode}-{a.Address.Capital}-{a.Address.Cost}-False";
    static RecoveryCohortPlan.Address[] Grid(DateTime birth,F3mWalletEvidence.Checkpoint e)=>
        (from book in e.Books
         from mode in F3mShadowBook.Modes
         from cost in new[]{1,2}
         select new RecoveryCohortPlan.Address(book.Birth,checked((int)book.Capital),mode,cost,
             book.Birth<birth?"older":book.Birth==birth?"primary":"anniversary")).ToArray();
    internal IsolatedCoordinatorCheckpoint ExportIsolatedCoordinator(DateTime boundary)
    {
        if(boundary.Kind!=DateTimeKind.Utc||!PrimaryFunded||paperLatency!=null||primaryPaper||configureShadow!=null||
           daily.Watermark>boundary)
            throw new InvalidDataException("COORDINATOR_UNSUPPORTED_SCOPE");
        var evidenceState=evidence.ExportCheckpoint();
        var grid=Grid(birth,evidenceState);
        var addresses=arms.Select(arm=>{
            var options=grid.Select(a=>new ShadowAddress(a,recoveredKeys.Contains((a.Birth,a.Mode,a.Capital,a.Cost))))
                .Where(a=>ShadowId(a)==arm.Scope.Id&&a.Address.Birth==arm.Birth).ToArray();
            if(options.Length!=1)throw new InvalidDataException("COORDINATOR_SHADOW_ADDRESS");
            return options[0];
        }).ToArray();
        ValidateGrid(birth,boundary,evidenceState,addresses,pendingCohorts.ToArray());
        double initial=0;
        Primary.Scope.Run(()=>initial=Cp220ShadowCapital.Initial);
        Simulation.PaperSimulationCheckpoint Capture(Arm a)
        {
            Simulation.PaperSimulationCheckpoint? snap=null;
            a.Scope.Run(()=>snap=a.Wallet.ExportPaperSimulation(a.Scope.Id,boundary,coordinator:true));
            return snap!;
        }
        return new(2,birth,boundary,initial,Mode,daily.ExportCheckpoint(),evidenceState,
            btc.Rows.ToArray(),Capture(Primary),arms.Select(Capture).ToArray(),addresses,pendingCohorts.ToArray());
    }
    static void ValidateGrid(DateTime birth,DateTime boundary,F3mWalletEvidence.Checkpoint evidenceState,
        ShadowAddress[] addresses,RecoveryCohortPlan.Address[] pending)
    {
        if(evidenceState.Books==null||addresses==null||pending==null||addresses.Any(x=>x==null||x.Address==null)||
           pending.Any(x=>x==null))throw new InvalidDataException("COORDINATOR_GRID_MISSING");
        var grid=Grid(birth,evidenceState);
        var actual=addresses.Select(x=>x.Address).Concat(pending).ToArray();
        if(grid.Length<18||grid.Length>42||grid.Distinct().Count()!=grid.Length||
           actual.Length!=grid.Length||actual.Distinct().Count()!=actual.Length||!grid.ToHashSet().SetEquals(actual)||
           addresses.Any(a=>a.Address.Birth>=boundary||a.Address.Role=="older"&&!a.Recovered||a.Address.Role=="anniversary"&&a.Recovered)||
           pending.Any(a=>a.Role!="anniversary"||a.Birth<evidenceState.Certified))
            throw new InvalidDataException("COORDINATOR_GRID_MISMATCH");
        var expected=RecoveryCohortPlan.Build(birth,grid.Min(a=>a.Birth),
            grid.Any(a=>a.Role=="anniversary")?birth.AddYears(1).AddDays(1):birth.AddDays(1));
        if(!expected.ToHashSet().SetEquals(grid))throw new InvalidDataException("COORDINATOR_FROZEN_GRID");
    }
    Arm RecreatePromoted(ShadowAddress spec)
    {
        var a=spec.Address;
        var settings=NativeRecoveryBootstrap.Settings(a);
        // Historical promotion already detached the input reader and converted
        // seed admission to broker frames. Rebind to the restored shared daily
        // feed, with the same native profile and old cohort identity.
        settings["RESEARCH_F3M_CAAE_XAU"]=null;
        settings["RESEARCH_F3M_NATIVE_SEED"]="broker-recovered";
        var scope=new NativeArmContext(ShadowId(spec),settings);
        Simulation? sim=null;
        scope.Run(()=>{
            var profile=NativeRecoveryBootstrap.Profile(a);
            var scenario=F3mHistoricalReplayProfile.Configure(profile,'B',a.Cost);
            Cp220Execution.Reset();
            sim=new(scenario,new(),new(),new(new(),new()),new(new(),new()),new(),new(),
                evidence:evidence.Receive(a.Mode,a.Capital,a.Cost,a.Birth),
                brokerDaily:a.Mode=="I"?daily:null);
            sim.InitializePromotedCheckpointTarget(new DateTime(9998,12,31,0,0,0,DateTimeKind.Utc));
        });
        return new(scope,sim!,a.Birth);
    }
    internal static BrokerNativeEngine ImportIsolatedCoordinator(IsolatedCoordinatorCheckpoint c,DateTime boundary)
    {
        if(c==null||c.Version!=2||c.Birth.Kind!=DateTimeKind.Utc||c.Birth.TimeOfDay!=TimeSpan.Zero||
           boundary.Kind!=DateTimeKind.Utc||c.Boundary!=boundary||c.Birth>boundary||
           c.Mode is not("I" or "X" or "M")||!double.IsFinite(c.InitialPrimary)||c.InitialPrimary<=0||
           c.Daily==null||c.Daily.Watermark>boundary||c.Evidence==null||c.Evidence.Birth!=c.Birth||c.Evidence.Certified>boundary||
           c.LatestBtc==null||c.LatestBtc.Length>1||c.LatestBtc.Any(x=>x.At>=boundary)||
           c.Shadows==null||c.Addresses==null||c.Shadows.Length!=c.Addresses.Length||
           c.Primary==null||c.Primary.Selector==null||c.Primary.Selector.Mode!=c.Mode||c.Primary.BoundEvidence||c.Primary.PromotedHistorical||
           c.Shadows.Any(x=>x==null||x.Selector!=null||!x.BoundEvidence)||
           c.Shadows.Append(c.Primary).Select(x=>x.WalletId).Distinct(StringComparer.Ordinal).Count()!=c.Shadows.Length+1)
            throw new InvalidDataException("COORDINATOR_IDENTITY");
        ValidateGrid(c.Birth,boundary,c.Evidence,c.Addresses,c.PendingCohorts);
        if(c.Addresses.Zip(c.Shadows).Any(z=>ShadowId(z.First)!=z.Second.WalletId||z.First.Recovered!=z.Second.PromotedHistorical))
            throw new InvalidDataException("COORDINATOR_SCOPE_IDENTITY");
        var feed=F3mDailyFeed.ImportCheckpoint(c.Daily);
        var restoredEvidence=F3mWalletEvidence.ImportCheckpoint(c.Evidence);
        var fresh=new BrokerNativeEngine(c.Birth,feed,c.InitialPrimary,_=>{},isolatedEvidence:restoredEvidence);
        if(c.LatestBtc.Length==1)fresh.LatestBtc(c.LatestBtc[0]);
        fresh.arms.Clear();
        fresh.pendingCohorts.AddRange(c.PendingCohorts);
        void Restore(Arm arm,Simulation.PaperSimulationCheckpoint state)
        {
            arm.Scope.Run(()=>arm.Wallet.ImportPaperSimulation(state,arm.Scope.Id,boundary,coordinator:true));
        }
        Restore(fresh.Primary,c.Primary);
        foreach(var pair in c.Addresses.Zip(c.Shadows)){
            var spec=pair.First;var a=spec.Address;
            var arm=spec.Recovered?fresh.RecreatePromoted(spec):
              fresh.Create(a.Mode,a.Capital,a.Cost,false,0,null,
                 restoredEvidence.Receive(a.Mode,a.Capital,a.Cost,a.Birth),a.Birth);
            Restore(arm,pair.Second);fresh.arms.Add(arm);
            if(spec.Recovered)fresh.recoveredKeys.Add((a.Birth,a.Mode,a.Capital,a.Cost));
        }
        fresh.Mode=c.Mode;
        return fresh;
    }
    internal void AdvanceIsolatedDaily(DateTime through)=>daily.Advance(through);
}
