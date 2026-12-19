using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;

namespace Rizan.Research;

public sealed class MarketContinuity
{
    public string Symbol { get; set; } = "";
    public long LastClosedUtcTicks { get; set; }
    public long LastTickUtcTicks { get; set; }
    public long AcceptedBars { get; set; }
    public long DuplicateBars { get; set; }
    public long RegressedBars { get; set; }
    public long InvalidBars { get; set; }
    public long MissingCalendarMinutes { get; set; }
    public long ValidQuotes { get; set; }
    public long InvalidQuotes { get; set; }
    public long RegressedQuotes { get; set; }

    public bool ObserveBar(DateTime open, DateTime observed, double o, double h, double l, double c)
    {
        if (open.Ticks % TimeSpan.TicksPerMinute != 0 ||
            observed.Ticks - open.Ticks < TimeSpan.TicksPerMinute ||
            !double.IsFinite(o) || !double.IsFinite(h) || !double.IsFinite(l) || !double.IsFinite(c) ||
            l <= 0 || h < l || o < l || o > h || c < l || c > h)
        {
            InvalidBars++;
            return false;
        }
        if (LastClosedUtcTicks != 0 && open.Ticks == LastClosedUtcTicks)
        {
            DuplicateBars++;
            return false;
        }
        if (open.Ticks < LastClosedUtcTicks)
        {
            RegressedBars++;
            return false;
        }
        if (LastClosedUtcTicks != 0)
            MissingCalendarMinutes += Math.Max(0, (open.Ticks - LastClosedUtcTicks) / TimeSpan.TicksPerMinute - 1);
        LastClosedUtcTicks = open.Ticks;
        AcceptedBars++;
        return true;
    }

    public bool ObserveQuote(DateTime time, DateTime observed, double bid, double ask)
    {
        if (time > observed || !double.IsFinite(bid) || !double.IsFinite(ask) || bid <= 0 || ask < bid)
        {
            InvalidQuotes++;
            return false;
        }
        if (time.Ticks < LastTickUtcTicks)
        {
            RegressedQuotes++;
            return false;
        }
        LastTickUtcTicks = time.Ticks;
        ValidQuotes++;
        return true;
    }

    public bool IsValid(DateTime now) =>
        !string.IsNullOrWhiteSpace(Symbol) && LastClosedUtcTicks >= 0 && LastClosedUtcTicks <= now.Ticks &&
        LastClosedUtcTicks % TimeSpan.TicksPerMinute == 0 && LastTickUtcTicks >= 0 &&
        LastTickUtcTicks <= now.Ticks && AcceptedBars >= 0 && DuplicateBars >= 0 &&
        RegressedBars >= 0 && InvalidBars >= 0 && MissingCalendarMinutes >= 0 &&
        ValidQuotes >= 0 && InvalidQuotes >= 0 && RegressedQuotes >= 0 &&
        (AcceptedBars == 0 ? LastClosedUtcTicks == 0 : LastClosedUtcTicks > 0) &&
        (ValidQuotes == 0 ? LastTickUtcTicks == 0 : LastTickUtcTicks > 0);
}

public sealed class ContinuitySnapshot
{
    public int Schema { get; set; } = 1;
    public int Sessions { get; set; }
    public MarketContinuity[] Feeds { get; set; } = Array.Empty<MarketContinuity>();

    public static ContinuitySnapshot Open(string? raw, string[] symbols, DateTime now)
    {
        if (symbols.Length != 3 || symbols.Any(string.IsNullOrWhiteSpace) ||
            symbols.Distinct(StringComparer.OrdinalIgnoreCase).Count() != 3)
            throw new InvalidOperationException("invalid symbol configuration");
        var state = raw == null
            ? new ContinuitySnapshot { Feeds = symbols.Select(s => new MarketContinuity { Symbol = s }).ToArray() }
            : JsonSerializer.Deserialize<ContinuitySnapshot>(raw) ?? throw new InvalidOperationException("empty snapshot");
        if (state.Schema != 1 || state.Sessions < 0 || state.Sessions == int.MaxValue ||
            state.Feeds == null || state.Feeds.Length != symbols.Length ||
            !state.Feeds.Select(f => f?.Symbol).SequenceEqual(symbols) ||
            !state.Feeds.All(f => f != null && f.IsValid(now)))
            throw new InvalidOperationException("incompatible or invalid snapshot");
        state.Sessions++;
        return state;
    }

    public string Encode() => JsonSerializer.Serialize(this);
}
