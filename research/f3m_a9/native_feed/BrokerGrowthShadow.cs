namespace Rizan.F3m;

internal sealed class BrokerGrowthShadow
{
    private readonly F3mEurGrowth _eur = new();
    private readonly F3mNativeXauTape.Stream _xau = new(new F3mXauSwing(true, true, true), at => at.Hour >= 12);
    private readonly F3mBtcGrowth _btc = new();

    internal int EurMinutes { get; private set; }
    internal int XauMinutes { get; private set; }
    internal int BtcMinutes { get; private set; }
    internal int EurSignals { get; private set; }
    internal int XauPrimary { get; private set; }
    internal int XauDisplacement { get; private set; }
    internal int XauSwingCandidates { get; private set; }
    internal int BtcCore { get; private set; }
    internal int BtcRouterCandidates { get; private set; }
    internal int BtcCompression { get; private set; }

    internal void OpenEur(F3mSource15.Quote? quote)
    {
        if (quote is { } q && _eur.Open(q.At, q.Bid) is not null)
            EurSignals++;
    }

    internal void CloseFx(F3mSource15.Minute? euro, F3mSource15.Minute? gold)
    {
        if (euro is { } e)
        {
            _eur.Close(AsRow(e), e.At.AddMinutes(1));
            EurMinutes++;
        }
        if (gold is { } x)
        {
            _xau.Close(AsRow(x));
            XauMinutes++;
            XauPrimary += _xau.Primary.Count;
            XauDisplacement += _xau.Displacement.Count;
            XauSwingCandidates += _xau.Proposals.Count;
            _xau.Primary.Clear();
            _xau.Displacement.Clear();
            _xau.Proposals.Clear();
            _xau.Confirmations.Clear();
        }
    }

    internal void CloseBtc(F3mSource15.Minute? bitcoin)
    {
        if (bitcoin is not { } b)
            return;
        _btc.Close(AsRow(b), mark =>
        {
            if ((mark.Incumbent ?? mark.Breakout) is not null)
                BtcCore++;
            if (mark.RouterCandidate is not null)
                BtcRouterCandidates++;
            if (mark.BullCompression is not null)
                BtcCompression++;
        });
        BtcMinutes++;
    }

    // XAU broker admission, rollover and order accounting have separate inputs.
    // No admission flags are inferred from completed tick bars.
    private static Row AsRow(F3mSource15.Minute minute) =>
        new(minute.At, minute.O, minute.H, minute.L, minute.C, minute.Spread, 0, false, false);
}
