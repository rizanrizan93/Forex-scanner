using System.Globalization;

sealed class UnifiedXauVintageContext
{
    public readonly record struct YieldMove(int BasisPoints, DateTime AvailableUtc);
    public readonly record struct Observation(YieldMove? Real, YieldMove? Nominal, bool? NewsBlocked);
    readonly Dictionary<DateTime, Observation> entries;

    public UnifiedXauVintageContext(IEnumerable<string> csv)
    {
        using var lines = csv.GetEnumerator();
        if (!lines.MoveNext() || lines.Current.TrimStart('\uFEFF') !=
            "decision_utc,dfii10_delta_bp,dgs10_delta_bp,dfii10_available_utc,dgs10_available_utc,yield_buy_allowed,yield_sell_allowed,known_news_window")
            throw new ArgumentException("Invalid vintage context header");

        entries = new();
        DateTime previous = default;
        while (lines.MoveNext())
        {
            var fields = lines.Current.Split(',');
            if (fields.Length != 8)
                throw new ArgumentException("Invalid vintage context row");
            DateTime at = ParseUtc(fields[0]);
            var real = ParseYield(fields[1], fields[3], at);
            var nominal = ParseYield(fields[2], fields[4], at);
            if (at <= previous || bool.Parse(fields[5]) != (real is YieldMove r && r.BasisPoints <= 0) ||
                bool.Parse(fields[6]) != (nominal is YieldMove n && n.BasisPoints >= 0))
                throw new ArgumentException("Invalid or inconsistent vintage context");
            entries.Add(at, new(real, nominal, fields[7] == "" ? null : bool.Parse(fields[7])));
            previous = at;
        }
        if (entries.Count == 0)
            throw new ArgumentException("Empty vintage context");
    }

    static DateTime ParseUtc(string text)
    {
        if (!(text.EndsWith("Z", StringComparison.Ordinal) || text.EndsWith("+00:00", StringComparison.Ordinal)) ||
            !DateTimeOffset.TryParse(text, CultureInfo.InvariantCulture, DateTimeStyles.None, out var time))
            throw new ArgumentException("Vintage context requires an explicit UTC timestamp");
        return time.UtcDateTime;
    }

    static YieldMove? ParseYield(string value, string when, DateTime at)
    {
        if (value == "" && when == "")
            return null;
        var release = ParseUtc(when);
        if (release >= at || at - release > TimeSpan.FromDays(7))
            throw new ArgumentException("Vintage observation is future or stale");
        return new(int.Parse(value, NumberStyles.Integer, CultureInfo.InvariantCulture), release);
    }

    public bool TryDirection(DateTime at, int side, bool requireCalendar, out YieldMove selected)
    {
        selected = default;
        if (!entries.TryGetValue(at, out var row) || side is not (-1 or 1) ||
            (requireCalendar && row.NewsBlocked != false))
            return false;
        var yield = side == 1 ? row.Real : row.Nominal;
        if (yield is not YieldMove valid || (long)side * valid.BasisPoints > 0)
            return false;
        selected = valid;
        return true;
    }
}
