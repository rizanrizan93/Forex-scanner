using System.Security.Cryptography;
using System.Text.Json;

static class F3mEurGrowthQualification
{
    static Dictionary<DateTime, SignalPoint> Run(IEnumerable<Row> prices)
    {
        var result = new Dictionary<DateTime, SignalPoint>();
        var stream = new F3mEurGrowth();
        foreach (var price in prices)
        {
            if (stream.Open(price.At, price.Open) is { } signal) result.Add(price.At, signal);
            stream.Close(price, price.At.AddMinutes(1));
        }
        return result;
    }

    static string Hash(Dictionary<DateTime, SignalPoint> signals) =>
        Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(signals))).ToLowerInvariant();

    public static void Run(string path, int prefixYear)
    {
        var data = Data.Load(path, false, 9998);
        var batch = Data.EurTape(data);
        var stream = Run(data.Rows);
        var cut = new DateTime(prefixYear, 1, 1, 0, 0, 0, DateTimeKind.Utc);
        var prefix = Run(data.Rows.TakeWhile(row => row.At < cut));
        var perturbation = Run(data.Rows.Select(row => row.At >= cut ? row with {
            Open = row.Open * 1.03, High = row.High * 1.03, Low = row.Low * 1.03, Close = row.Close * 1.03
        } : row));
        var fullDiff = batch.Signals.Keys.Union(stream.Keys).Where(at =>
            batch.Signals.GetValueOrDefault(at) != stream.GetValueOrDefault(at)).ToArray();
        var physicalExpected = stream.Where(pair => pair.Key < cut).ToDictionary();
        bool prefixExact = Hash(prefix) == Hash(physicalExpected);
        bool futureExact = Hash(perturbation.Where(pair => pair.Key < cut).ToDictionary()) == Hash(physicalExpected);
        Console.WriteLine(JsonSerializer.Serialize(new {
            classification = "ACTUAL_EUR_GROWTH_STREAMING_SIGNAL_PARITY",
            rows = data.Rows.Length, last = data.Rows[^1].At,
            batch = batch.Signals.Count, stream = stream.Count,
            fullExact = fullDiff.Length == 0, differenceCount = fullDiff.Length, firstDifference = fullDiff.Take(5),
            batchHash = Hash(batch.Signals), streamHash = Hash(stream), cutoffExclusive = cut,
            prefix = prefix.Count, prefixExact, futureExact,
        }));
        if (fullDiff.Length != 0 || !prefixExact || !futureExact)
        {
            foreach (var at in fullDiff.Take(3))
                Console.Error.WriteLine(JsonSerializer.Serialize(new { at, batch = batch.Signals.GetValueOrDefault(at),
                    stream = stream.GetValueOrDefault(at) }));
            throw new InvalidOperationException("EUR growth signal parity failure");
        }
    }
}
