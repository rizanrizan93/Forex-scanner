using System.Text.Json;

// Actual BrokerNativeEngine native profiles and new-cohort wallet grid.
// No network, connected primary or observed-latency provider is allowed.
// Older/anniversary cohorts are explicitly refused until separate parity.
internal sealed partial class BrokerNativeEngine
{
    internal sealed record IsolatedCoordinatorCheckpoint(int Version,DateTime Birth,DateTime Boundary,
        double InitialPrimary,string Mode,F3mDailyFeed.Checkpoint Daily,F3mWalletEvidence.Checkpoint Evidence,
        Row[] LatestBtc,Simulation.PaperSimulationCheckpoint Primary,Simulation.PaperSimulationCheckpoint[] Shadows);
    internal IsolatedCoordinatorCheckpoint ExportIsolatedCoordinator(DateTime boundary)
    {
        if(boundary.Kind!=DateTimeKind.Utc||!PrimaryFunded||paperLatency!=null||primaryPaper||configureShadow!=null||
           recoveredKeys.Count!=0||pendingCohorts.Count!=0||arms.Count!=F3mShadowBook.Modes.Length*F3mWalletEvidence.Capitals.Length*2||
           arms.Any(a=>a.Birth!=birth)||daily.Watermark>boundary)
            throw new InvalidDataException("COORDINATOR_UNSUPPORTED_SCOPE");
        double initial=0;
        Primary.Scope.Run(()=>initial=Cp220ShadowCapital.Initial);
        Simulation.PaperSimulationCheckpoint Capture(Arm a)
        {
            Simulation.PaperSimulationCheckpoint? snap=null;
            a.Scope.Run(()=>snap=a.Wallet.ExportPaperSimulation(a.Scope.Id,boundary,coordinator:true));
            return snap!;
        }
        return new(1,birth,boundary,initial,Mode,daily.ExportCheckpoint(),evidence.ExportCheckpoint(),
            btc.Rows.ToArray(),Capture(Primary),arms.Select(Capture).ToArray());
    }
    internal static BrokerNativeEngine ImportIsolatedCoordinator(IsolatedCoordinatorCheckpoint c,DateTime boundary)
    {
        if(c==null||c.Version!=1||c.Birth.Kind!=DateTimeKind.Utc||c.Birth.TimeOfDay!=TimeSpan.Zero||
           boundary.Kind!=DateTimeKind.Utc||c.Boundary!=boundary||c.Birth>boundary||
           c.Mode is not("I" or "X" or "M")||!double.IsFinite(c.InitialPrimary)||c.InitialPrimary<=0||
           c.Daily==null||c.Daily.Watermark>boundary||c.Evidence==null||c.Evidence.Birth!=c.Birth||c.Evidence.Certified>boundary||
           c.LatestBtc==null||c.LatestBtc.Length>1||c.LatestBtc.Any(x=>x.At>=boundary)||
           c.Shadows==null||c.Shadows.Length!=F3mShadowBook.Modes.Length*F3mWalletEvidence.Capitals.Length*2||
           c.Primary==null||c.Primary.Selector==null||c.Primary.Selector.Mode!=c.Mode||c.Primary.BoundEvidence||
           c.Shadows.Any(x=>x==null||x.Selector!=null||!x.BoundEvidence)||
           c.Shadows.Append(c.Primary).Select(x=>x.WalletId).Distinct(StringComparer.Ordinal).Count()!=c.Shadows.Length+1)
            throw new InvalidDataException("COORDINATOR_IDENTITY");
        var feed=F3mDailyFeed.ImportCheckpoint(c.Daily);
        var restoredEvidence=F3mWalletEvidence.ImportCheckpoint(c.Evidence);
        var fresh=new BrokerNativeEngine(c.Birth,feed,c.InitialPrimary,_=>{},isolatedEvidence:restoredEvidence);
        if(c.LatestBtc.Length==1)fresh.LatestBtc(c.LatestBtc[0]);
        void Restore(Arm arm,Simulation.PaperSimulationCheckpoint state)
        {
            arm.Scope.Run(()=>arm.Wallet.ImportPaperSimulation(state,arm.Scope.Id,boundary,coordinator:true));
        }
        Restore(fresh.Primary,c.Primary);
        foreach(var pair in fresh.arms.Zip(c.Shadows))Restore(pair.First,pair.Second);
        fresh.Mode=c.Mode;
        return fresh;
    }
    internal void AdvanceIsolatedDaily(DateTime through)=>daily.Advance(through);
}
