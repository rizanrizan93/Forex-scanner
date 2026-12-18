using System.Text.Json;

sealed record F3mSeedInputs(string Eur, string Xau, string RawProfile, string RiskProfile);

// This historical driver delivers exactly the entry quote followed by the
// closed minute. It uses full warm-up history independently of a wallet's birth.
sealed class F3mHistoricalSeedInput : IDisposable
{
    readonly F3mSource15Qualification.Reader eur;
    readonly F3mSource15Qualification.Reader xau;
    readonly F3mNativeSeedAdmission admission;
    DateTime? pending;
    DateTime lastRequest;

    public F3mHistoricalSeedInput(string manifest)
    {
        var inputs = JsonSerializer.Deserialize<F3mSeedInputs>(File.ReadAllText(manifest))
            ?? throw new InvalidDataException("Missing native seed input configuration");
        admission = new F3mNativeSeedAdmission(inputs.RawProfile, inputs.RiskProfile);
        eur = new(inputs.Eur, 0);
        try
        {
            xau = new(inputs.Xau, 1);
        }
        catch
        {
            eur.Dispose();
            throw;
        }
    }

    DateTime NextAt =>
        eur.Current is { } e && (xau.Current is not { } x || e.At <= x.At) ?
        e.At : xau.Current?.At ?? DateTime.MaxValue;

    SeedPoint[] OpenNext(DateTime at)
    {
        pending = at;
        return admission.Open(eur.Current?.At == at ? eur.Current : null,
            xau.Current?.At == at ? xau.Current : null);
    }

    public SeedPoint[] OpenAt(DateTime at)
    {
        if (pending.HasValue || at <= lastRequest)
            throw new InvalidOperationException("Native seed feed is not chronological");
        lastRequest = at;
        while (NextAt < at)
        {
            OpenNext(NextAt);
            Close();
        }
        return NextAt == at ? OpenNext(at) : Array.Empty<SeedPoint>();
    }

    public void Close()
    {
        if (pending is not DateTime at) return;
        admission.Close(at.AddMinutes(1));
        if (eur.Current?.At == at) eur.Next();
        if (xau.Current?.At == at) xau.Next();
        pending = null;
    }

    public void Dispose()
    {
        eur.Dispose();
        xau.Dispose();
    }
}
