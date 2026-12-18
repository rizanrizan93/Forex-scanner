using E = Rizan.Portfolio.Eur;

// The original EUR growth feature and virtual risk state, updated from closed
// minutes. Decisions use the next physical entry quote and preceding closes.
sealed class F3mEurGrowth
{
    readonly Queue<double> hourlyEma = new();
    readonly Queue<E.Candle> priorQuarters = new();
    readonly Queue<double> trueRanges = new();
    readonly E.EurState virtualState = new();
    E.Candle? hourly, quarter, previousQuarter;
    DateTime lastOpen, asiaDay;
    double lastBid, asiaLow;
    int asiaCount, hourlyBias = 99, hourlyCount;
    bool pending;

    public SignalPoint? Open(DateTime at, double bid)
    {
        if (pending || at.Kind != DateTimeKind.Utc || at <= lastOpen
            || at.Ticks % TimeSpan.TicksPerMinute != 0 || !double.IsFinite(bid) || bid <= 0)
            throw new ArgumentException("Invalid EUR growth entry quote");
        pending = true;
        lastOpen = at;
        lastBid = bid;
        if (hourly is { } hour && hour.End(60) <= at)
        {
            double ema = hourlyEma.Count == 0 ? hour.Close
                : 2d / 51 * hour.Close + 49d / 51 * hourlyEma.Last();
            double slope = hourlyEma.Count == 3 ? ema - hourlyEma.Peek() : 0;
            hourlyBias = hour.Close > ema && slope > 0 ? 1
                : hour.Close < ema && slope < 0 ? -1 : 0;
            hourlyCount = hour.Count;
            if (hourlyEma.Count == 3) hourlyEma.Dequeue();
            hourlyEma.Enqueue(ema);
            hourly = null;
        }
        if (quarter is not { } bar || bar.End(15) > at) return null;
        quarter = null;
        var tr = bar.High - bar.Low;
        if (previousQuarter is { } prior)
            tr = Math.Max(tr, Math.Max(Math.Abs(bar.High - prior.Close), Math.Abs(bar.Low - prior.Close)));
        trueRanges.Enqueue(tr);
        if (trueRanges.Count > 14) trueRanges.Dequeue();
        var signal = bar.End(15) == at ? SignalAtOpen(at, bar) : null;
        priorQuarters.Enqueue(bar);
        if (priorQuarters.Count > 8) priorQuarters.Dequeue();
        previousQuarter = bar;

        if (signal is null) return null;
        var result = new SignalPoint(signal, virtualState.Fast, virtualState.Slow);
        if (virtualState.Virtual == null && (virtualState.LastExitUtc == default || at > virtualState.LastExitUtc))
            virtualState.Virtual = new() {
                AtUtc = at, LastUtc = at, LastClose = bid, Side = signal.Side, Distance = signal.Distance,
                Entry = bid + (signal.Side == 1 ? .00012 : 0) + signal.Side * .00001
            };
        return result;
    }

    E.Signal? SignalAtOpen(DateTime at, E.Candle bar)
    {
        var atr = trueRanges.Count == 14 ? trueRanges.Average() : double.NaN;
        var body = bar.High > bar.Low ? (bar.Close - bar.Open) / (bar.High - bar.Low) : double.NaN;
        var high = priorQuarters.Count == 8 ? priorQuarters.Max(row => row.High) : double.NaN;
        var low = priorQuarters.Count == 8 ? priorQuarters.Min(row => row.Low) : double.NaN;
        bool extra = false;
        if (previousQuarter is { } prior && at.Year >= 2019 && at.Hour >= 7 && at.Hour < 17
            && at.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday)
            && bar.Count >= 12 && hourlyBias == 0 && hourlyCount >= 48
            && asiaDay == at.Date && asiaCount >= 288)
        {
            var priorBody = prior.High > prior.Low ? (prior.Close - prior.Open) / (prior.High - prior.Low) : 0;
            extra = prior.End(15).Hour >= 6 && prior.Low < asiaLow && prior.Close > asiaLow
                && priorBody > .2 && bar.Close > prior.High && body > 0;
        }
        return E.FrozenCore.EurSignal(new(at, bar.Open, bar.High, bar.Low, bar.Close, bar.Count,
            atr, body, high, low, hourlyBias, extra));
    }

    public void Close(Row row, DateTime available)
    {
        if (!pending || row.At != lastOpen || row.Open != lastBid || available != row.At.AddMinutes(1))
            throw new ArgumentException("Invalid EUR growth minute close");
        var candle = new E.Candle(row.At, row.Open, row.High, row.Low, row.Close);
        hourly = Aggregate(hourly, candle, 60);
        quarter = Aggregate(quarter, candle, 15);
        if (row.At.Hour < 6)
        {
            if (asiaDay != row.At.Date)
            {
                asiaDay = row.At.Date;
                asiaLow = row.Low;
                asiaCount = 0;
            }
            asiaLow = Math.Min(asiaLow, row.Low);
            asiaCount++;
        }
        var outcome = virtualState.Virtual is { } position ? E.FrozenCore.VirtualStep(position, candle) : null;
        if (outcome is { } exit)
        {
            virtualState.Fast = 2d / 3 * exit.R + virtualState.Fast / 3;
            virtualState.Slow = 2d / 9 * exit.R + 7d / 9 * virtualState.Slow;
            virtualState.LastExitUtc = exit.AtUtc;
            virtualState.Virtual = null;
        }
        pending = false;
    }

    static E.Candle Aggregate(E.Candle? current, E.Candle row, int width) =>
        current is null ? row with { OpenUtc = E.FrozenCore.Floor(row.OpenUtc, width) }
            : current with { High = Math.Max(current.High, row.High), Low = Math.Min(current.Low, row.Low),
                Close = row.Close, Count = current.Count + 1 };
}
