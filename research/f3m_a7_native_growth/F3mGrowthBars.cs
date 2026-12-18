using Rizan.Portfolio;

// An incomplete aggregation is invisible until its nominal UTC close.
// Missing minutes are never filled with a synthetic observation.
sealed class F3mGrowthBucket(int minutes)
{
    readonly long width = TimeSpan.FromMinutes(minutes).Ticks;
    DateTime start;
    double open, high, low, close;
    int count;

    public DateTime End => count == 0 ? DateTime.MaxValue : start.AddTicks(width);

    public void Add(Row row)
    {
        if (count == 0)
        {
            start = new DateTime(row.At.Ticks - row.At.Ticks % width, DateTimeKind.Utc);
            open = row.Open;
            high = row.High;
            low = row.Low;
        }
        else
        {
            if (row.At >= End) throw new InvalidOperationException("Close the growth bucket before the next aggregate");
            high = Math.Max(high, row.High);
            low = Math.Min(low, row.Low);
        }
        close = row.Close;
        count++;
    }

    public BtcBar Take()
    {
        if (count == 0) throw new InvalidOperationException("Empty growth bucket");
        var result = new BtcBar(start, open, high, low, close, count);
        count = 0;
        return result;
    }
}

sealed class F3mGrowthFeatures
{
    const int HistoryLimit = 128;
    readonly List<EntryFamilies.Feature> bars = new(HistoryLimit + 1);
    double atr, up, down, fast, slow;

    public IReadOnlyList<EntryFamilies.Feature> Bars => bars;

    public EntryFamilies.Feature Add(BtcBar bar)
    {
        int i = bars.Count;
        double previous = i > 0 ? bars[^1].Bar.Close : bar.Open;
        double tr = Math.Max(bar.High - bar.Low, Math.Max(Math.Abs(bar.High - previous), Math.Abs(bar.Low - previous)));
        atr = i == 0 ? tr : atr + (tr - atr) / 14;
        up = i == 0 ? 0 : up + (Math.Max(0, bar.Close - previous) - up) / 14;
        down = i == 0 ? 0 : down + (Math.Max(0, previous - bar.Close) - down) / 14;
        fast = i == 0 ? bar.Close : fast + 2d / 21 * (bar.Close - fast);
        slow = i == 0 ? bar.Close : slow + 2d / 81 * (bar.Close - slow);
        double travel = 0;
        if (i >= 20)
        {
            for (int j = i - 19; j < i; j++) travel += Math.Abs(bars[j].Bar.Close - bars[j - 1].Bar.Close);
            travel += Math.Abs(bar.Close - previous);
        }
        double efficiency = i >= 20 && travel > 0 ? Math.Abs(bar.Close - bars[i - 20].Bar.Close) / travel : double.NaN;
        var feature = new EntryFamilies.Feature(bar, atr, fast, slow, down > 0 ? 100 - 100 / (1 + up / down) : 100, efficiency);
        bars.Add(feature);
        if (bars.Count > HistoryLimit) bars.RemoveAt(0);
        return feature;
    }
}
