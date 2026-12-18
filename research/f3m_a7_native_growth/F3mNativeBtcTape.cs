using System.Security.Cryptography;
using System.Text.Json;
using Rizan.Portfolio;

static class F3mNativeBtcTape
{
    internal sealed record Candidates(Dictionary<DateTime, BtcSignal> Core,
        Dictionary<DateTime, BtcSignal> Router, Dictionary<DateTime, BtcSignal> Compression);

    public static Candidates Generate(IEnumerable<Row> rows)
    {
        var core = new Dictionary<DateTime, BtcSignal>();
        var router = new Dictionary<DateTime, BtcSignal>();
        var compress = new Dictionary<DateTime, BtcSignal>();
        var stream = new F3mBtcGrowth();
        void Add(F3mBtcGrowthMark mark)
        {
            if ((mark.Incumbent ?? mark.Breakout) is { } first) core.Add(first.At, first);
            if (mark.RouterCandidate is { } candidate) router.Add(candidate.At, candidate);
            if (mark.BullCompression is { } extra) compress.Add(extra.At, extra);
        }
        foreach (var row in rows) stream.Close(row, Add);
        return new Candidates(core, router, compress);
    }

    public static Dictionary<DateTime, BtcSignal> Select(Data data, Candidates candidates)
    {
        var combined = new Dictionary<DateTime, BtcSignal>(candidates.Core);
        if (NativeArmContext.GetSetting("RESEARCH_BTC_H4_COMPRESS32") != "1") return combined;
        var proposals = candidates.Router.Values.Select(signal =>
            new ResearchShadowRouter.Candidate(signal.At, signal.Origin, signal.Side, signal.Atr, 2, 8, 4320)).ToList();
        foreach (var selected in ResearchShadowRouter.Select(data, proposals, true))
            combined.Add(selected.At, candidates.Router[selected.At]);
        return combined;
    }

    public static void Qualify(string path, int prefixYear)
    {
        var data = Data.LoadBtc(path);
        var raw = data.Rows.Select(row => new BtcBar(row.At, row.Open, row.High, row.Low, row.Close)).ToList();
        var hourly = BtcCore.Aggregate(raw, 60);
        var quarter = BtcCore.Aggregate(raw, 240);
        var batch = ResearchBtc.Attach(data, BtcCore.Signals(hourly, quarter), "", false);
        var batchExtra = ResearchBtc.Compression(data);
        var batchRaw = BtcCore.Signals(hourly, quarter);
        EntryFamilies.MergeBtc(batchRaw, quarter);
        var stream = Generate(data.Rows);
        var actual = Select(data, stream);
        var cutoff = new DateTime(prefixYear, 1, 1, 0, 0, 0, DateTimeKind.Utc);
        var prefix = Generate(data.Rows.TakeWhile(row => row.At < cutoff));
        var altered = Generate(data.Rows.Select(row => row.At < cutoff ? row : row with
        {
            Open = row.Open * 1.03, High = row.High * 1.03, Low = row.Low * 1.03, Close = row.Close * 1.03
        }));

        static string Hash(IEnumerable<KeyValuePair<DateTime, BtcSignal>> values) =>
            Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(values.OrderBy(p => p.Key).Select(p => p.Value))))
                .ToLowerInvariant();
        static int Diff(Dictionary<DateTime, BtcSignal> left, Dictionary<DateTime, BtcSignal> right) =>
            left.Keys.Union(right.Keys).Count(at => left.GetValueOrDefault(at) != right.GetValueOrDefault(at));
        bool Prefix(Candidates observed) =>
            Hash(observed.Core.Where(p => p.Key < cutoff)) == Hash(stream.Core.Where(p => p.Key < cutoff)) &&
            Hash(observed.Router.Where(p => p.Key < cutoff)) == Hash(stream.Router.Where(p => p.Key < cutoff)) &&
            Hash(observed.Compression.Where(p => p.Key < cutoff)) == Hash(stream.Compression.Where(p => p.Key < cutoff));
        var before = Diff(batchRaw, stream.Core);
        var main = Diff(batch, actual);
        var extra = Diff(batchExtra, stream.Compression);
        var prefixExact = Prefix(prefix);
        var futureExact = Prefix(altered);
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            classification = "ACTUAL_NATIVE_BTC_GROWTH_PARITY", rows = data.Rows.Length, last = data.Rows[^1].At,
            incumbentAndBreakout = new { batch = batchRaw.Count, stream = stream.Core.Count, differences = before, sha256 = Hash(stream.Core) },
            routerCandidates = stream.Router.Count,
            selected = new { batch = batch.Count, stream = actual.Count, differences = main, sha256 = Hash(actual) },
            optionalCompression = new { batch = batchExtra.Count, stream = stream.Compression.Count, differences = extra, sha256 = Hash(stream.Compression) },
            cutoff, prefixExact, futureExact
        }));
        if (before + main + extra != 0 || !prefixExact || !futureExact)
        {
            foreach (var (old, current) in new[] { (batchRaw, stream.Core), (batch, actual), (batchExtra, stream.Compression) })
                foreach (var at in old.Keys.Union(current.Keys).Where(at => old.GetValueOrDefault(at) != current.GetValueOrDefault(at)).Take(4))
                    Console.Error.WriteLine(JsonSerializer.Serialize(new { at, old = old.GetValueOrDefault(at), current = current.GetValueOrDefault(at) }));
            throw new InvalidOperationException("BTC growth parity failed");
        }
    }
}
