using System.Text.Json;

// The coordinator certifies a decision only after advancing every shadow arm
// whose next market frame precedes the decision. Delayed fills stay queued.
sealed class F3mWalletEvidence
{
    public static readonly int[] Capitals = { 100, 500, 2500 };
    readonly record struct Event(int Capital, string Mode, int Cost, DateTime At, string Kind, double Value);
    readonly PriorityQueue<Event, (DateTime At, long Sequence)> pending = new();
    readonly Dictionary<int, F3mShadowBook> books;
    readonly DateTime birth;
    DateTime certified;
    long sequence;

    public F3mWalletEvidence(DateTime birth)
    {
        this.birth = birth;
        certified = birth;
        books = Capitals.ToDictionary(capital => capital,
            capital => new F3mShadowBook($"Y{birth.Year}_C{capital}", birth, capital));
    }

    public Cp220GrowthSelector NewMedium() => new(books[100], books.Values);

    public Action<DateTime, string, double> Receive(string mode, int capital, int cost)
    {
        if (!books.ContainsKey(capital) || !F3mShadowBook.Modes.Contains(mode, StringComparer.Ordinal)
            || cost is not (1 or 2)) throw new ArgumentException("Invalid Medium shadow wallet identity");
        return (at, kind, value) =>
        {
            if (at.Kind != DateTimeKind.Utc || at < certified)
                throw new InvalidOperationException("Late or non-UTC historical wallet event");
            pending.Enqueue(new Event(capital, mode, cost, at, kind, value), (at, sequence++));
        };
    }

    public void Certify(DateTime before)
    {
        if (before.Kind != DateTimeKind.Utc || before < certified)
            throw new InvalidOperationException("Invalid Medium wallet evidence watermark");
        while (pending.TryPeek(out var item, out _) && item.At < before)
        {
            pending.Dequeue();
            books[item.Capital].Ingest(item.At, item.Mode, item.Cost, item.Kind, item.Value);
        }
        foreach (var book in books.Values) book.Advance(before);
        certified = before;
    }

    public void WriteAudit(string path)
    {
        var cohorts = books.Select(pair => new
        {
            capital = pair.Key, events = pair.Value.Events,
            marks = pair.Value.Prior(certified).GroupBy(mark => mark.Mode).ToDictionary(g => g.Key, g => g.Count())
        });
        File.WriteAllText(path, JsonSerializer.Serialize(new { birth, certified, unpublished = pending.Count, cohorts }));
    }

    public static void SelfTest()
    {
        var birth = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc);
        var day = birth.AddDays(1);
        var evidence = new F3mWalletEvidence(birth);
        var normal = evidence.Receive("I", 100, 1);
        var stress = evidence.Receive("I", 100, 2);

        normal(day.AddHours(2), "cash", 10000);
        normal(day.AddSeconds(-1), "cash", 110);
        normal(day, "cash", 115);
        stress(day.AddSeconds(-1), "cash", 105);
        evidence.Certify(day);
        var book = evidence.books[100];
        if (book.Events != 2 || book.Prior(day).Length != 0)
            throw new InvalidOperationException("Pending event leaked into the decision");

        evidence.Certify(day.AddSeconds(1));
        var mark = book.Prior(day.AddSeconds(1)).Single(row => row.Mode == "I");
        if (book.Events != 3 || mark.Normal != 110 || mark.Stress != 105)
            throw new InvalidOperationException("Daily mark included same-boundary activity");

        try { normal(day, "cash", 20000); }
        catch (InvalidOperationException)
        {
            Console.WriteLine("A7C PASS future exclusion, daily-boundary exclusion and late rejection");
            return;
        }
        throw new InvalidOperationException("Accepted a late shadow wallet event");
    }
}
