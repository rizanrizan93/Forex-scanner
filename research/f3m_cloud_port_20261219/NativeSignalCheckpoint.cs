using Rizan.Portfolio;

// Validation shared only by the disconnected checkpoint adapters.
internal static class NativeSignalCheckpoint
{
    internal static bool Clock(DateTime at,DateTime boundary)=>at==default||(at.Kind==DateTimeKind.Utc&&at<=boundary);
    internal static bool Price(double o,double h,double l,double c)=>double.IsFinite(o)&&double.IsFinite(h)&&double.IsFinite(l)&&
        double.IsFinite(c)&&l>0&&h>=Math.Max(o,c)&&l<=Math.Min(o,c);
    internal static bool Bar(BtcBar? b,DateTime boundary)=>b!=null&&b.At.Kind==DateTimeKind.Utc&&b.At<boundary&&
        b.Count>0&&Price(b.Open,b.High,b.Low,b.Close);
    internal static bool Row(Row r,DateTime boundary)=>r.At.Kind==DateTimeKind.Utc&&r.At<boundary&&
        Price(r.Open,r.High,r.Low,r.Close)&&double.IsFinite(r.Spread)&&r.Spread>=0;
    internal static bool Candidate(ResearchShadowRouter.Candidate? c,DateTime boundary)=>c!=null&&
        c.At.Kind==DateTimeKind.Utc&&c.At<=boundary&&!string.IsNullOrWhiteSpace(c.Origin)&&(c.Side is -1 or 1)&&
        new[]{c.Atr,c.Sl,c.Tp}.All(v=>double.IsFinite(v)&&v>0)&&c.Hold>0;
}
