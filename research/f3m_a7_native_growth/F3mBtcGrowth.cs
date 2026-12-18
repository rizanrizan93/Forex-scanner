using Rizan.Portfolio;

readonly record struct F3mBtcGrowthMark(BtcSignal? Incumbent, BtcSignal? Breakout,
    BtcSignal? RouterCandidate, BtcSignal? BullCompression);

sealed class F3mBtcGrowth
{
    readonly F3mGrowthBucket hour = new(60);
    readonly F3mGrowthBucket fourHours = new(240);
    readonly F3mGrowthFeatures hourly = new();
    readonly F3mGrowthFeatures quarterly = new();
    DateTime watermark;
    double h4Atr;

    public void Close(Row row, Action<F3mBtcGrowthMark> emit)
    {
        if (row.At.Kind != DateTimeKind.Utc || row.At.Ticks % TimeSpan.TicksPerMinute != 0 || row.At < watermark)
            throw new ArgumentException("Late or non-UTC BTC growth minute", nameof(row));
        Advance(row.At, emit);
        hour.Add(row);
        fourHours.Add(row);
        Advance(row.At.AddMinutes(1), emit);
    }

    public void Advance(DateTime through, Action<F3mBtcGrowthMark> emit)
    {
        if (through.Kind != DateTimeKind.Utc || through < watermark)
            throw new ArgumentException("BTC growth watermark regression", nameof(through));
        while (hour.End <= through || fourHours.End <= through)
        {
            DateTime at = hour.End < fourHours.End ? hour.End : fourHours.End;
            bool hasQuarter = fourHours.End == at;
            bool hasHour = hour.End == at;
            BtcSignal? buy = null, breakout = null, router = null, sell = null, bull = null;
            if (hasQuarter)
            {
                var bar = fourHours.Take();
                var previous = quarterly.Bars.Count == 0 ? bar.Open : quarterly.Bars[^1].Bar.Close;
                var tr = Math.Max(bar.High - bar.Low, Math.Max(Math.Abs(bar.High - previous), Math.Abs(bar.Low - previous)));
                h4Atr = quarterly.Bars.Count == 0 ? tr : h4Atr + (tr - h4Atr) * (2d / 15);
                var feature = quarterly.Add(bar);
                var q = quarterly.Bars;
                if (q.Count > 100 && bar.Count >= 192 && at.Hour < 8 && Trend(feature) == 1
                    && feature.Atr > 0 && (bar.Close - bar.Open) / feature.Atr > 1.4 && bar.Close > q[^2].Bar.High)
                    buy = new BtcSignal(at, 1, feature.Atr, bar.Close);
                breakout = EntryFamilies.BtcEvaluate(q, q.Count - 1);
                router = H4Candidate(at, bar, q);
            }
            if (hasHour)
            {
                hourly.Add(hour.Take());
                sell = Sell(at);
                bull = BullCompression(at);
            }

            // The historical baseline resolves conflicts before applying the side gate.
            BtcSignal? core = buy != null && sell != null ? null
                : buy != null && BtcEntryGate.BuyAllowed(quarterly.Bars[^1].Efficiency, quarterly.Bars[^1].Bar.Count) ? buy
                : sell != null && BtcEntryGate.SellAllowed(hourly.Bars[^1].Rsi, hourly.Bars[^1].Bar.Count) ? sell : null;
            BtcSignal? admitted = core ?? breakout;
            if (admitted != null || router != null || bull != null)
                emit(new F3mBtcGrowthMark(core, breakout, admitted == null ? router : null, bull));
        }
        watermark = through;
    }

    static int Trend(EntryFamilies.Feature f) =>
        f.Bar.Close > f.E80 && f.E20 > f.E80 ? 1 : f.Bar.Close < f.E80 && f.E20 < f.E80 ? -1 : 0;

    BtcSignal? H4Candidate(DateTime at, BtcBar b, IReadOnlyList<EntryFamilies.Feature> q)
    {
        int i = q.Count - 1;
        if (i < 32 || b.Count != 240 || !double.IsFinite(h4Atr) || h4Atr <= 0
            || at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday
            || at.DayOfWeek == DayOfWeek.Friday && at.Hour >= 22) return null;
        var (high, low) = Range(q, i, 32);
        return high - low < 4 * h4Atr && b.Close > high + .025 * h4Atr && b.Close > b.Open
            ? new BtcSignal(at, 1, h4Atr, b.Close, EntryFamilies.BtcH4Compress32) : null;
    }

    BtcSignal? Sell(DateTime at)
    {
        var h = hourly.Bars;
        var q = quarterly.Bars;
        int i = h.Count - 1;
        var f = h[i];
        var b = f.Bar;
        if (i < 100 || q.Count < 13 || Trend(q[^1]) != -1 || b.Count < 48 || f.Atr <= 0) return null;
        var (hi, lo) = Range(h, i, 16);
        if (RecentRange(h, i) / 4 >= h[i - 1].Atr * .7 || b.Close > hi + .1 * f.Atr || b.Close >= lo - .1 * f.Atr)
            return null;
        double ratio = f.Atr / Math.Max(h[i - 20].Atr, 1e-12);
        return Math.Abs(b.Close - b.Open) > 2.5 * f.Atr || f.Rsi < 25 || ratio < .6 || ratio > 1.8
            ? null : new BtcSignal(at, -1, f.Atr, b.Close);
    }

    BtcSignal? BullCompression(DateTime at)
    {
        var h = hourly.Bars;
        var q = quarterly.Bars;
        int i = h.Count - 1;
        if (i < 100 || at.Year < 2019 || at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday
            || q.Count < 101 || !EntryFamilies.Complete(h, i, 16, 60)) return null;
        var f = h[i];
        var b = f.Bar;
        var v = q[^1];
        if (v.Bar.Count < 192 || at - v.Bar.At.AddHours(4) > TimeSpan.FromHours(4)
            || v.Bar.Close <= v.E80 || v.E20 <= v.E80 || v.Efficiency < .2 || !double.IsFinite(v.Efficiency))
            return null;
        var (high, _) = Range(h, i, 16);
        return f.Atr <= 0 || RecentRange(h, i) / 4 >= h[i - 1].Atr * .7 || b.Close <= high + .1 * f.Atr
            || b.Close <= b.Open || b.Close - b.Open > 2.5 * f.Atr || f.Rsi < 45 || f.Rsi > 75
            ? null : new BtcSignal(at, 1, f.Atr, b.Close, EntryFamilies.BtcBullCompress);
    }

    static (double High, double Low) Range(IReadOnlyList<EntryFamilies.Feature> features, int end, int size)
    {
        double high = double.NegativeInfinity, low = double.PositiveInfinity;
        for (int j = end - size; j < end; j++)
        {
            high = Math.Max(high, features[j].Bar.High);
            low = Math.Min(low, features[j].Bar.Low);
        }
        return (high, low);
    }

    static double RecentRange(IReadOnlyList<EntryFamilies.Feature> h, int end)
    {
        double range = 0;
        for (int j = end - 4; j < end; j++) range += h[j].Bar.High - h[j].Bar.Low;
        return range;
    }
}
