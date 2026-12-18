using System.Globalization;

// Drives the A4 daily adapter from certified historical minute closes. The
// wallet clock cannot access the buffered minute until its close time.
sealed class F3mHistoricalDailyInput : IDisposable
{
    readonly StreamReader reader;
    string? next;
    DateTime nextAt;
    DateTime last;
    public F3mDailyFeed Feed { get; }

    public F3mHistoricalDailyInput(string path)
    {
        reader = File.OpenText(path);
        try
        {
            if (reader.ReadLine() is not string header ||
                !header.StartsWith("timestamp,open,high,low,close,", StringComparison.Ordinal))
                throw new InvalidDataException("Unexpected XAU historical schema");
            ReadNext();
            if (next is null) throw new InvalidDataException("Empty XAU history");
            Feed = new F3mDailyFeed(nextAt.Date);
        }
        catch
        {
            reader.Dispose();
            throw;
        }
    }

    void ReadNext()
    {
        next = reader.ReadLine();
        if (next is null) return;
        nextAt = DateTimeOffset.ParseExact(next.AsSpan(0, 25), "yyyy-MM-dd HH:mm:sszzz",
            CultureInfo.InvariantCulture, DateTimeStyles.None).UtcDateTime;
        if (nextAt <= last) throw new InvalidDataException("XAU history is not strictly ordered");
        last = nextAt;
    }

    public void Advance(DateTime at)
    {
        while (next is string row && nextAt.AddMinutes(1) <= at)
        {
            var values = row.Split(',', 6);
            var high = double.Parse(values[2], CultureInfo.InvariantCulture);
            var close = double.Parse(values[4], CultureInfo.InvariantCulture);
            Feed.Ingest(nextAt, high, close, nextAt.AddMinutes(1));
            ReadNext();
        }
        Feed.Advance(at);
    }

    public void Dispose() => reader.Dispose();
}
