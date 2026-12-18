using System.Text.Json;

sealed class F3mNativeSeedAdmission
{
    sealed record Geometry(int Risk, int Sl, int Tp, int Hold);
    readonly Dictionary<int, Geometry> geometry;
    readonly F3mSource15 generator = new();
    readonly F3mSeedTrialBook[] books = { new(0), new(1) };
    F3mSource15.Minute? eur, xau;
    bool open;

    public int[] Settled { get; } = new int[2];
    public int[] Pending => books.Select(book => book.Pending).ToArray();

    public F3mNativeSeedAdmission(string rawProfile, string riskProfile)
    {
        var raw = Modules(rawProfile);
        var risk = Modules(riskProfile);
        geometry = raw.ToDictionary(pair => pair.Key, pair =>
        {
            var module = risk[1000 + 10 * pair.Key];
            return new Geometry(pair.Value.Risk, module.Sl, module.Tp, module.Hold);
        });
    }

    static Dictionary<int, SeedModule> Modules(string path)
    {
        var profile = JsonSerializer.Deserialize<AnnualCase[]>(File.ReadAllText(path))!.Single();
        return profile.Seed!.Modules!.ToDictionary(module => module.Id);
    }

    static F3mSource15.Quote? Quote(F3mSource15.Minute? minute) =>
        minute is { } row ? new(row.At, row.O, row.Spread) : null;

    // Capture entry decisions before the funding/trial book sees the minute HLC.
    public SeedPoint[] Open(F3mSource15.Minute? eur, F3mSource15.Minute? xau,
        Action<F3mSource15.Signal, F3mSeedRisk.Decision>? observe = null)
    {
        if (open) throw new InvalidOperationException("Previous seed market minute is still open");
        this.eur = eur;
        this.xau = xau;
        var signals = generator.Open(Quote(eur), Quote(xau));
        open = true;
        if (signals.Length == 0 && books[0].Pending == 0 && books[1].Pending == 0)
            return Array.Empty<SeedPoint>();

        var accepted = new List<SeedPoint>(signals.Length);
        for (int sid = 0; sid < books.Length; sid++)
        {
            var minute = sid == 0 ? eur : xau;
            if (minute is not { } row) continue;
            var book = books[sid];
            var candidates = signals.Where(signal => signal.Symbol == sid).ToArray();
            if (candidates.Length == 0 && book.Pending == 0) continue;
            book.Open(row.At, row.O, row.Spread);
            foreach (var signal in candidates)
            {
                var rule = geometry[signal.Family];
                var decision = book.Candidate(signal.Family, rule.Risk, signal.Side, signal.Atr,
                    signal.Anchor, rule.Sl, rule.Tp, rule.Hold);
                observe?.Invoke(signal, decision);
                if (decision.Keep)
                    accepted.Add(new SeedPoint(signal.At, sid, signal.Side, 1 + (decision.EncodedId << 8),
                        signal.Atr, signal.Anchor));
            }
        }
        return accepted.ToArray();
    }

    public void Close(DateTime available)
    {
        if (!open) throw new InvalidOperationException("No seed market minute is open");
        for (int sid = 0; sid < books.Length; sid++)
        {
            var minute = sid == 0 ? eur : xau;
            var book = books[sid];
            if (minute is { } row && book.IsOpen)
                Settled[sid] += book.Close(new(row.At, row.O, row.H, row.L, row.Spread), available);
        }
        generator.Close(eur, xau, available);
        open = false;
    }
}
