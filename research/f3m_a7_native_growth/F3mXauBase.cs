using Rizan.Portfolio;
using X = Rizan.Portfolio.Xau;

sealed class F3mXauTrend
{
    readonly Queue<double> fastHistory = new(3);
    double fast, slow;

    public int Count { get; private set; }
    public int Bias { get; private set; }
    public BtcBar? Current { get; private set; }
    public BtcBar? Previous { get; private set; }

    public void Add(BtcBar bar)
    {
        const double a50 = 2d / 51;
        const double a200 = 2d / 201;
        fast = Count == 0 ? bar.Close : a50 * bar.Close + (1 - a50) * fast;
        slow = Count == 0 ? bar.Close : a200 * bar.Close + (1 - a200) * slow;
        Bias = Count < 2 ? 0
            : bar.Close > slow && fast >= fastHistory.Peek() ? 1
            : bar.Close < slow && fast <= fastHistory.Peek() ? -1 : 0;
        if (fastHistory.Count == 2) fastHistory.Dequeue();
        fastHistory.Enqueue(fast);
        Count++;
        Previous = Current;
        Current = bar;
    }
}

sealed class F3mXauBase
{
    readonly F3mXauTrend hourly = new(), quarters = new();
    readonly F3mXauTrend fullHourly = new(), fullQuarters = new();
    readonly List<X.Candle> fives = new(49);
    readonly List<double> atrs = new(49);
    readonly Queue<double> tr = new(15);
    int count, longSweep = -100, shortSweep = -100;
    double longHigh, longLow, shortLow, shortHigh;
    double fit1 = double.NaN, fit2 = double.NaN, std1 = double.NaN, std2 = double.NaN;
    BtcBar? fullFive;

    public void Hour(BtcBar bar)
    {
        hourly.Add(bar);
        if (bar.Count == 60) fullHourly.Add(bar);
    }

    public void Quarter(BtcBar bar)
    {
        quarters.Add(bar);
        if (bar.Count == 15) fullQuarters.Add(bar);
    }

    public (X.Signal? Signal, int Confirmation) Five(BtcBar bar)
    {
        var at = bar.At.AddMinutes(5);
        var b = new X.Candle(bar.At, bar.Open, bar.High, bar.Low, bar.Close, bar.Count);
        var previous = fives.Count > 0 ? fives[^1] : null;
        double range = b.High - b.Low;
        if (previous != null)
            range = Math.Max(range, Math.Max(Math.Abs(b.High - previous.Close), Math.Abs(b.Low - previous.Close)));
        tr.Enqueue(range);
        if (tr.Count > 14) tr.Dequeue();
        double atr = tr.Count == 14 ? tr.Average() : double.NaN;
        int i = count++;
        bool up = hourly.Bias == 1 && quarters.Bias == 1;
        bool down = hourly.Bias == -1 && quarters.Bias == -1;
        bool longTrigger = false, shortTrigger = false;
        double anchor = double.NaN;
        if (double.IsFinite(atr))
        {
            if (i - longSweep is > 0 and <= 3 && b.Close > longHigh + .05 * atr && b.Close > b.Open)
            {
                longTrigger = true;
                anchor = longLow - .1 * atr;
                longSweep = -100;
            }
            if (i - shortSweep is > 0 and <= 3 && b.Close < shortLow - .05 * atr && b.Close < b.Open)
            {
                shortTrigger = true;
                anchor = shortHigh + .1 * atr;
                shortSweep = -100;
            }
            if (i >= 24)
            {
                var prior = fives.Skip(fives.Count - 24);
                var low = prior.Min(row => row.Low);
                var high = prior.Max(row => row.High);
                if (b.Low < low && b.Close > low) { longSweep = i; longHigh = b.High; longLow = b.Low; }
                if (b.High > high && b.Close < high) { shortSweep = i; shortLow = b.Low; shortHigh = b.High; }
            }
        }

        bool buy = i >= 49 && b.Close > fit1 - 1.5 * std1 && previous!.Close <= fit2 - 1.5 * std2
            && b.Close > b.Open && up;
        bool other = i >= 49 && b.Close < fit1 + 1.5 * std1 && previous!.Close >= fit2 + 1.5 * std2
            && b.Close < b.Open && down;
        bool sell = shortTrigger && down && !(longTrigger && up);
        fives.Add(b);
        atrs.Add(atr);
        if (fives.Count > 48) { fives.RemoveAt(0); atrs.RemoveAt(0); }
        UpdateRegression();

        X.Signal? signal = null;
        if (count >= 100 && hourly.Count >= 200 && quarters.Count >= 200 && at.Year >= Period.StartYear
            && at.Hour >= ReplaySizing.StartHour && at.Hour < 17
            && at.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday))
        {
            if (sell) signal = new X.Signal(at, -1, 0, atr, anchor);
            else if (buy && !other)
                signal = new X.Signal(at, 1, 0, atr, fives.TakeLast(3).Min(row => row.Low) - .1 * atr);
        }
        if (signal == null && hourly.Count >= 200 && CompressionEntry.EligibleTime(at))
            signal = CompressionEntry.Evaluate(fives, atrs.ToArray(), fives.Count - 1, hourly.Bias, at, hourly.Current!.Count);

        int confirmation = Confirmation(bar, at);
        if (bar.Count == 5) fullFive = bar;
        return (signal, confirmation);
    }

    void UpdateRegression()
    {
        if (fives.Count < 48) return;
        double mean = 0, weighted = 0;
        for (int j = 0; j < 48; j++)
        {
            mean += fives[j].Close / 48;
            weighted += j * fives[j].Close;
        }
        double slope = (weighted - 48d * 47 / 2 * mean) / (48d * (48d * 48 - 1) / 12);
        double variance = 0;
        for (int j = 0; j < 48; j++) variance += Math.Pow(fives[j].Close - mean, 2) / 48;
        fit2 = fit1;
        std2 = std1;
        fit1 = mean + slope * 47 / 2;
        std1 = Math.Sqrt(variance);
    }

    int Confirmation(BtcBar bar, DateTime at)
    {
        int side = fullHourly.Bias;
        if (bar.Count != 5 || fullFive is not { } earlier || fullHourly.Count < 3 || fullQuarters.Count < 2
            || side == 0 || side != fullQuarters.Bias || at - fullQuarters.Current!.At.AddMinutes(15) > TimeSpan.FromMinutes(15)
            || at - fullHourly.Current!.At.AddHours(1) > TimeSpan.FromHours(1)) return 0;
        var b = fullQuarters.Current;
        var previous = fullQuarters.Previous!;
        bool confirmed = side > 0
            ? bar.Close > earlier.High && bar.Close > bar.Open && b.Close > previous.High && b.Close > b.Open
            : bar.Close < earlier.Low && bar.Close < bar.Open && b.Close < previous.Low && b.Close < b.Open;
        return confirmed ? side : 0;
    }
}
