namespace Rizan.F3m;

internal sealed class BrokerMinuteClock
{
    private sealed class Minute
    {
        internal F3mSource15.Quote Opening { get; }
        private double _high, _low, _close;

        internal Minute(DateTime at, double bid, double ask)
        {
            Opening = new(at, bid, ask - bid);
            _high = _low = _close = bid;
        }

        internal void Add(double bid)
        {
            _high = Math.Max(_high, bid);
            _low = Math.Min(_low, bid);
            _close = bid;
        }

        internal F3mSource15.Minute Close() =>
            new(Opening.At, Opening.Bid, _high, _low, _close, Opening.Spread);
    }

    private readonly Dictionary<(int Symbol, DateTime At), Minute> _minutes = new();
    private readonly DateTime[] _lastTick = new DateTime[2];
    private readonly Func<int, DateTime, bool> _marketOpen;
    private readonly Action<F3mSource15.Quote?, F3mSource15.Quote?, DateTime> _open;
    private readonly Action<F3mSource15.Minute?, F3mSource15.Minute?, DateTime> _close;
    private DateTime _cursor;
    private DateTime _lastObservation;
    private bool _opened;

    internal BrokerMinuteClock(DateTime started, Func<int, DateTime, bool> marketOpen,
        Action<F3mSource15.Quote?, F3mSource15.Quote?, DateTime> open,
        Action<F3mSource15.Minute?, F3mSource15.Minute?, DateTime> close)
    {
        _cursor = AtMinute(started).AddMinutes(1);
        _lastObservation = started;
        _marketOpen = marketOpen;
        _open = open;
        _close = close;
    }

    internal void Tick(int symbol, DateTime at, double bid, double ask, DateTime observed)
    {
        var minute = AtMinute(at);
        if (symbol is < 0 or > 1 || observed.Kind != DateTimeKind.Utc || at > observed ||
            at < _lastTick[symbol] ||
            !double.IsFinite(bid) || !double.IsFinite(ask) || bid <= 0 || ask < bid)
            throw new InvalidOperationException("F3M_INVALID_BROKER_TICK");

        if (minute < _cursor)
        {
            // Old ticks from the partial startup minute may arrive before the first full frame.
            // Once a minute has been published, a late tick invalidates the feed.
            if (!HasPublishedMinute && !_opened)
                return;
            throw new InvalidOperationException("F3M_TICK_AFTER_CERTIFICATION");
        }

        if (!_marketOpen(symbol, minute))
            throw new InvalidOperationException("F3M_TICK_OUTSIDE_DECLARED_SESSION");

        _lastTick[symbol] = at;
        if (_minutes.TryGetValue((symbol, minute), out var bar))
            bar.Add(bid);
        else
            _minutes.Add((symbol, minute), new Minute(minute, bid, ask));
        Advance(observed);
    }

    internal bool HasPublishedMinute { get; private set; }

    internal void Advance(DateTime observed)
    {
        if (observed.Kind != DateTimeKind.Utc || observed < _lastObservation)
            throw new InvalidOperationException("F3M_BROKER_CLOCK_REGRESSION");
        _lastObservation = observed;

        while (_cursor <= observed)
        {
            var end = _cursor.AddMinutes(1);
            _minutes.TryGetValue((0, _cursor), out var eur);
            _minutes.TryGetValue((1, _cursor), out var xau);
            var eurExpected = _marketOpen(0, _cursor);
            var xauExpected = _marketOpen(1, _cursor);
            if (!_opened)
            {
                if ((eurExpected && eur is null) || (xauExpected && xau is null))
                {
                    if (observed >= end)
                        throw new InvalidOperationException("F3M_EXPECTED_OPENING_QUOTE_MISSING");
                    return;
                }
                if (eur is null && xau is null)
                {
                    if (observed < end)
                        return;
                    _cursor = end;
                    continue;
                }
                if (observed >= end)
                    throw new InvalidOperationException("F3M_OPEN_OBSERVED_AFTER_MINUTE");
                _open(eur?.Opening, xau?.Opening, observed);
                _opened = true;
            }

            if (observed < end)
                return;

            // An open session must progress to the next minute before its prior ticks are final.
            // A reported session close allows its last minute to finish after the short grace.
            var graceExpired = observed >= end.AddSeconds(15);
            var eurClosed = eur is null || _lastTick[0] >= end || (graceExpired && !_marketOpen(0, end));
            var xauClosed = xau is null || _lastTick[1] >= end || (graceExpired && !_marketOpen(1, end));
            if (!eurClosed || !xauClosed)
            {
                if (graceExpired)
                    throw new InvalidOperationException("F3M_BROKER_WATERMARK_STALLED");
                return;
            }

            _close(eur?.Close(), xau?.Close(), observed);
            _minutes.Remove((0, _cursor));
            _minutes.Remove((1, _cursor));
            _opened = false;
            HasPublishedMinute = true;
            _cursor = end;
        }
    }

    private static DateTime AtMinute(DateTime value)
    {
        if (value.Kind != DateTimeKind.Utc)
            throw new ArgumentException("F3M_BROKER_UTC_REQUIRED");
        return value.AddTicks(-(value.Ticks % TimeSpan.TicksPerMinute));
    }
}
