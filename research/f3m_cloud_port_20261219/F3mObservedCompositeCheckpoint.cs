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

// Checkpoint-only typed codec. NaN is a native, explicitly admitted
// uninitialized indicator sentinel, not a missing quote or a broker price.
// Finite numbers remain JSON numbers; infinities and arbitrary strings fail.
// Import validators still enforce each field's native domain and chronology.
internal static class F3mDurableJson
{
    internal static readonly System.Text.Json.JsonSerializerOptions Options=Create();
    static System.Text.Json.JsonSerializerOptions Create(){
        var o=new System.Text.Json.JsonSerializerOptions();
        o.Converters.Add(new NativeDouble());
        return o;
    }
    sealed class NativeDouble : System.Text.Json.Serialization.JsonConverter<double>
    {
        public override double Read(ref System.Text.Json.Utf8JsonReader reader,Type type,System.Text.Json.JsonSerializerOptions options){
            if(reader.TokenType==System.Text.Json.JsonTokenType.Number&&reader.TryGetDouble(out double v)&&double.IsFinite(v))return v;
            if(reader.TokenType==System.Text.Json.JsonTokenType.String&&reader.ValueTextEquals("NaN"))return double.NaN;
            throw new System.Text.Json.JsonException("CHECKPOINT_INVALID_DOUBLE");
        }
        public override void Write(System.Text.Json.Utf8JsonWriter writer,double value,System.Text.Json.JsonSerializerOptions options){
            if(double.IsFinite(value))writer.WriteNumberValue(value);
            else if(double.IsNaN(value))writer.WriteStringValue("NaN");
            else throw new System.Text.Json.JsonException("CHECKPOINT_INFINITE_DOUBLE");
        }
    }
}
