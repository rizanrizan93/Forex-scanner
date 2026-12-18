using Rizan.Portfolio;

sealed class F3mXauSwing
{
    sealed class RangeState(int capacity)
    {
        readonly Queue<BtcBar> bars = new(capacity);
        double previous;
        public int Count { get; private set; }
        public double Atr { get; private set; }
        public double Fast { get; private set; }
        public double Slow { get; private set; }

        public void Read(BtcBar bar)
        {
            double pc = Count > 0 ? previous : bar.Open;
            double tr = Math.Max(bar.High - bar.Low, Math.Max(Math.Abs(bar.High - pc), Math.Abs(bar.Low - pc)));
            Atr = Count == 0 ? tr : Atr + (tr - Atr) * 2 / 15;
            Fast = Count == 0 ? bar.Close : Fast + (bar.Close - Fast) * 2 / 13;
            Slow = Count == 0 ? bar.Close : Slow + (bar.Close - Slow) * 2 / 49;
            previous = bar.Close;
        }

        public (double High, double Low) Range(int length)
        {
            double high = double.NegativeInfinity, low = double.PositiveInfinity;
            foreach (var bar in bars.Skip(bars.Count - length))
            {
                high = Math.Max(high, bar.High);
                low = Math.Min(low, bar.Low);
            }
            return (high, low);
        }

        public void Commit(BtcBar bar)
        {
            if (bars.Count == capacity) bars.Dequeue();
            bars.Enqueue(bar);
            Count++;
        }
    }

    readonly RangeState twoHours = new(32), fourHours = new(24);
    double e20, e80;
    int dailyCount, trend;
    readonly bool h2 = NativeArmContext.GetSetting("RESEARCH_XAU_H2_COMPRESS32") == "1";
    readonly bool sweep = NativeArmContext.GetSetting("RESEARCH_XAU_H4_SWEEP16") == "1";
    readonly bool h4Trend = NativeArmContext.GetSetting("RESEARCH_XAU_H4_TREND24") == "1";

    public bool Enabled => h2 || sweep || h4Trend;

    public void Day(BtcBar bar)
    {
        e20 = dailyCount == 0 ? bar.Close : e20 + (bar.Close - e20) * 2 / 21;
        e80 = dailyCount == 0 ? bar.Close : e80 + (bar.Close - e80) * 2 / 81;
        trend = dailyCount >= 79 ? Math.Sign(e20 - e80) : 0;
        dailyCount++;
    }

    static bool Eligible(DateTime at) => at.Year >= 2019 && at.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday)
        && (at.DayOfWeek != DayOfWeek.Friday || at.Hour < 20);

    public void Two(BtcBar bar, Action<ResearchShadowRouter.Candidate> emit)
    {
        var at = bar.At.AddHours(2);
        twoHours.Read(bar);
        double atr = twoHours.Atr;
        if (h2 && twoHours.Count >= 32 && bar.Count == 120 && double.IsFinite(atr) && atr > 0 && Eligible(at))
        {
            var (hi, lo) = twoHours.Range(32);
            if (hi - lo < 4 * atr && bar.Close > hi + .025 * atr && bar.Close > bar.Open)
                emit(new(at, EntryFamilies.XauH2Compress32, 1, atr, 1.5, 4, 1440));
        }
        twoHours.Commit(bar);
    }

    public void Four(BtcBar bar, Action<ResearchShadowRouter.Candidate> emit)
    {
        var at = bar.At.AddHours(4);
        fourHours.Read(bar);
        double atr = fourHours.Atr;
        if (Eligible(at) && trend > 0 && atr > 0 && bar.Close > bar.Open)
        {
            if (sweep && fourHours.Count >= 16 && bar.Count == 240 && double.IsFinite(atr))
            {
                var (_, low) = fourHours.Range(16);
                if (bar.Low < low - .05 * atr && bar.Close > low + .05 * atr)
                    emit(new(at, EntryFamilies.XauH4Sweep16, 1, atr, 2, 6, 2880));
            }
            if (h4Trend && fourHours.Count >= 48 && bar.Count >= 180 && fourHours.Fast > fourHours.Slow)
            {
                var (high, _) = fourHours.Range(24);
                if (bar.Close > high + .025 * atr)
                    emit(new(at, EntryFamilies.XauH4Trend24, 1, atr, 1.5, 4, 4320));
            }
        }
        fourHours.Commit(bar);
    }
}
