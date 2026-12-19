using System.Reflection;
using System.Text.Json;

namespace Rizan.F3m;

internal sealed class BrokerSeedLifecycle
{
    private readonly record struct Geometry(int Risk, int Stop, int Target, int Hold);
    private readonly Dictionary<int, Geometry> _geometry;
    private readonly F3mSource15 _source = new();
    private readonly F3mSeedTrialBook[] _books = { new(0), new(1) };

    internal int Raw { get; private set; }
    internal int Admitted { get; private set; }
    internal int Settled { get; private set; }
    internal int Pending => _books.Sum(book => book.Pending);
    internal int CompletedMinutes { get; private set; }

    internal BrokerSeedLifecycle()
    {
        var baseline = Modules("F3m.Source15Profile");
        var paired = Modules("F3m.Cp117Profile");
        _geometry = baseline.ToDictionary(item => item.Key, item =>
        {
            var module = paired[1000 + 10 * item.Key];
            return new Geometry(item.Value.GetProperty("Risk").GetInt32(), module.GetProperty("Sl").GetInt32(),
                module.GetProperty("Tp").GetInt32(), module.GetProperty("Hold").GetInt32());
        });
    }

    internal void Open(F3mSource15.Quote? eur, F3mSource15.Quote? xau, DateTime observed)
    {
        var minute = (eur ?? xau)!.Value.At;
        if (observed.Kind != DateTimeKind.Utc || observed < minute || observed >= minute.AddMinutes(1))
            throw new InvalidOperationException("F3M_SEED_OPEN_NOT_OBSERVED_IN_MINUTE");
        var signals = _source.Open(eur, xau);
        foreach (var (id, quote) in new[] { (0, eur), (1, xau) })
        {
            if (quote is not { } open)
                continue;
            var book = _books[id];
            book.Open(open.At, open.Bid, open.Spread);
            foreach (var signal in signals.Where(signal => signal.Symbol == id))
            {
                var geometry = _geometry[signal.Family];
                Raw++;
                var result = book.Candidate(signal.Family, geometry.Risk, signal.Side, signal.Atr,
                    signal.Anchor, geometry.Stop, geometry.Target, geometry.Hold);
                if (result.Keep)
                    Admitted++;
            }
        }
    }

    internal void Close(F3mSource15.Minute? eur, F3mSource15.Minute? xau, DateTime observed)
    {
        var at = (eur ?? xau)!.Value.At;
        foreach (var (id, minute) in new[] { (0, eur), (1, xau) })
        {
            if (minute is { } bar)
                Settled += _books[id].Close(new(bar.At, bar.O, bar.H, bar.L, bar.Spread), observed);
        }
        // This model uses the minute boundary as its feature timestamp. The clock has
        // already observed and certified completion before exposing it to this model.
        _source.Close(eur, xau, at.AddMinutes(1));
        CompletedMinutes++;
    }

    private static Dictionary<int, JsonElement> Modules(string name)
    {
        using var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(name)
            ?? throw new InvalidOperationException($"Missing frozen profile {name}");
        using var document = JsonDocument.Parse(stream);
        return document.RootElement[0].GetProperty("Seed").GetProperty("Modules").EnumerateArray()
            .ToDictionary(module => module.GetProperty("Id").GetInt32(), module => module.Clone());
    }
}
