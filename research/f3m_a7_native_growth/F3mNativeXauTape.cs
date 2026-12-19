using System.Security.Cryptography;
using System.Text.Json;
using Rizan.Portfolio;
using X = Rizan.Portfolio.Xau;

static class F3mNativeXauTape
{
    internal sealed class Stream(F3mXauSwing swing, Func<DateTime, bool> canStart)
    {
        // Process longer closes first when several periods end at the same instant.
        readonly F3mGrowthBucket[] buckets = { new(1440), new(240), new(120), new(60), new(15), new(5) };
        readonly F3mGrowthFeatures hourlyExtras = new();
        readonly F3mXauBase original = new(canStart);
        DateTime watermark;

        public readonly Dictionary<DateTime, SignalPoint> Primary = new(), Displacement = new();
        public readonly Dictionary<DateTime, int> Confirmations = new();
        public readonly List<ResearchShadowRouter.Candidate> Proposals = new();

        public void Close(Row row)
        {
            if (row.At.Kind != DateTimeKind.Utc || row.At.Ticks % TimeSpan.TicksPerMinute != 0 || row.At < watermark)
                throw new ArgumentException("Late or non-UTC XAU growth minute", nameof(row));
            Advance(row.At);
            for (int i = 0; i < buckets.Length; i++)
                if (i >= 3 || swing.Enabled && row.At.Year >= 2018) buckets[i].Add(row);
            Advance(row.At.AddMinutes(1));
        }

        void Advance(DateTime through)
        {
            while (true)
            {
                int next = -1;
                DateTime at = DateTime.MaxValue;
                for (int i = 0; i < buckets.Length; i++)
                    if (buckets[i].End < at) { next = i; at = buckets[i].End; }
                if (at > through || next < 0) break;
                var bar = buckets[next].Take();
                switch (next)
                {
                    case 0: swing.Day(bar); break;
                    case 1: swing.Four(bar, Proposals.Add); break;
                    case 2: swing.Two(bar, Proposals.Add); break;
                    case 3:
                        original.Hour(bar);
                        hourlyExtras.Add(bar);
                        var h = hourlyExtras.Bars;
                        if (EntryFamilies.XauEvaluate(h, h.Count - 1, at) is { } displacement)
                            Displacement.Add(at, new SignalPoint(displacement));
                        break;
                    case 4: original.Quarter(bar); break;
                    case 5:
                        var (signal, side) = original.Five(bar);
                        if (signal != null) Primary.Add(at, new SignalPoint(signal));
                        if (side != 0) Confirmations.Add(at, side);
                        break;
                }
            }
            watermark = through;
        }
    }

#if REPLAY
    static Stream Generate(IEnumerable<Row> rows)
    {
        var stream = new Stream(new F3mXauSwing(
            NativeArmContext.GetSetting("RESEARCH_XAU_H2_COMPRESS32") == "1",
            NativeArmContext.GetSetting("RESEARCH_XAU_H4_SWEEP16") == "1",
            NativeArmContext.GetSetting("RESEARCH_XAU_H4_TREND24") == "1"),
            at => at.Year >= Period.StartYear && at.Hour >= ReplaySizing.StartHour);
        foreach (var row in rows) stream.Close(row);
        return stream;
    }

    static (Tape Primary, Tape Extra) Project(Data data, Stream stream)
    {
        var extra = new Dictionary<DateTime, SignalPoint>(stream.Displacement);
        foreach (var selected in ResearchShadowRouter.Select(data, stream.Proposals, false))
        {
            int index = data.Lower(selected.At);
            if (index == 0 || index >= data.Rows.Length || data.Rows[index].At != selected.At) continue;
            extra.TryAdd(selected.At, new SignalPoint(new X.Signal(selected.At, selected.Side, 0, selected.Atr,
                data.Rows[index - 1].Close, selected.Origin)));
        }
        return (new Tape(stream.Primary, stream.Confirmations), new Tape(extra, new()));
    }

    public static (Tape Primary, Tape Extra) Build(Data data) => Project(data, Generate(data.Rows));

    public static void Qualify(string path, int prefixYear)
    {
        Period.StartYear = 2012;
        var data = Data.Load(path, true, 9998);
        var expected = Data.XauTape(data);
        var expectedExtra = ResearchXau.Generate(data);
        var stream = Generate(data.Rows);
        var (actual, extra) = Project(data, stream);
        var cutoff = new DateTime(prefixYear, 1, 1, 0, 0, 0, DateTimeKind.Utc);
        var prefix = Generate(data.Rows.TakeWhile(row => row.At < cutoff));
        var altered = Generate(data.Rows.Select(row => row.At < cutoff ? row : row with
        {
            Open = row.Open * 1.03, High = row.High * 1.03, Low = row.Low * 1.03, Close = row.Close * 1.03
        }));

        static string Hash<T>(IEnumerable<KeyValuePair<DateTime, T>> values) =>
            Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(values.OrderBy(p => p.Key)))).ToLowerInvariant();
        static int Diff<T>(Dictionary<DateTime, T> old, Dictionary<DateTime, T> fresh) =>
            old.Keys.Union(fresh.Keys).Count(at => !EqualityComparer<T>.Default.Equals(old.GetValueOrDefault(at)!, fresh.GetValueOrDefault(at)!));
        bool Prefix(Stream observed) =>
            Hash(observed.Primary.Where(p => p.Key < cutoff)) == Hash(stream.Primary.Where(p => p.Key < cutoff)) &&
            Hash(observed.Displacement.Where(p => p.Key < cutoff)) == Hash(stream.Displacement.Where(p => p.Key < cutoff)) &&
            Hash(observed.Confirmations.Where(p => p.Key < cutoff)) == Hash(stream.Confirmations.Where(p => p.Key < cutoff)) &&
            observed.Proposals.Where(p => p.At < cutoff).SequenceEqual(stream.Proposals.Where(p => p.At < cutoff));
        var primary = Diff(expected.Signals, actual.Signals);
        var additions = Diff(expectedExtra.Signals, extra.Signals);
        var confirmations = Diff(expected.Confirmations, actual.Confirmations);
        var prefixExact = Prefix(prefix);
        var futureExact = Prefix(altered);
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            classification = "ACTUAL_NATIVE_XAU_GROWTH_PARITY", rows = data.Rows.Length, last = data.Rows[^1].At,
            primary = new { batch = expected.Signals.Count, stream = actual.Signals.Count, differences = primary, sha256 = Hash(actual.Signals) },
            added = new { batch = expectedExtra.Signals.Count, stream = extra.Signals.Count, differences = additions, sha256 = Hash(extra.Signals) },
            confirmations = new { batch = expected.Confirmations.Count, stream = actual.Confirmations.Count,
                differences = confirmations, sha256 = Hash(actual.Confirmations) },
            routerCandidates = stream.Proposals.Count, cutoff, prefixExact, futureExact
        }));
        if (primary + additions + confirmations != 0 || !prefixExact || !futureExact)
        {
            foreach (var (old, current) in new[] { (expected.Signals, actual.Signals), (expectedExtra.Signals, extra.Signals) })
                foreach (var at in old.Keys.Union(current.Keys).Where(at => old.GetValueOrDefault(at) != current.GetValueOrDefault(at)).Take(4))
                    Console.Error.WriteLine(JsonSerializer.Serialize(new { at, old = old.GetValueOrDefault(at), current = current.GetValueOrDefault(at) }));
            throw new InvalidOperationException("XAU growth parity failed");
        }
    }
#endif
}
