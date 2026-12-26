using Rizan.CTrader;
internal sealed partial class BrokerNativeEngine
{
    // Distinguish completed feature-minute chronology from the observed time
    // at which cTrader actually closes that minute. This first composite accepts
    // only a complete Close whose wallet certifications are identical. Gaps,
    // unfinished receipts, and actual broker-linked primary remain unsupported.
    internal sealed record CompositeCheckpoint(int Version,DateTime LogicalBoundary,DateTime ObservedThrough,
        IsolatedCoordinatorCheckpoint Coordinator,BrokerNativeSignals.Checkpoint Signals);
    internal CompositeCheckpoint ExportIsolatedComposite(BrokerNativeSignals signals,DateTime logical,DateTime observed,F3mBrokerRecoveryAnchor.State? anchor=null,F3mBrokerRecoveryAnchor.Prefix? expected=null)
    {
        if(logical.Kind!=DateTimeKind.Utc||logical.Ticks%TimeSpan.TicksPerMinute!=0||
           observed.Kind!=DateTimeKind.Utc||observed<logical||daily.Watermark!=logical||
           !ReferenceEquals(signals.CheckpointDaily,daily))
            throw new InvalidDataException("COMPOSITE_CLOCK_OR_SHARED_FEED");
        var wallets=ExportIsolatedCoordinator(observed,anchor,expected);
        return new(1,logical,observed,wallets,signals.ExportCheckpoint(logical));
    }
    internal static (BrokerNativeEngine Engine,BrokerNativeSignals Signals) ImportIsolatedComposite(CompositeCheckpoint c,
        DateTime logical,DateTime observed,IsolatedRuntime? runtime=null,F3mBrokerRecoveryAnchor.State? anchor=null,F3mBrokerRecoveryAnchor.Prefix? expected=null,int firstGrowthYear=2012)
    {
        if(c==null||c.Version!=1||c.LogicalBoundary!=logical||c.ObservedThrough!=observed||
           logical.Kind!=DateTimeKind.Utc||logical.Ticks%TimeSpan.TicksPerMinute!=0||observed.Kind!=DateTimeKind.Utc||
           observed<logical||c.Coordinator==null||c.Coordinator.Boundary!=observed||
           c.Coordinator.Daily.Watermark!=logical||c.Signals==null||c.Signals.Boundary!=logical||
           c.Signals.FirstGrowthYear!=firstGrowthYear)
            throw new InvalidDataException("COMPOSITE_CHECKPOINT_IDENTITY");
        var engine=ImportIsolatedCoordinator(c.Coordinator,observed,runtime,anchor,expected);
        var signals=new BrokerNativeSignals(engine.daily,firstGrowthYear);
        signals.ImportCheckpoint(c.Signals,logical);
        return (engine,signals);
    }
}
