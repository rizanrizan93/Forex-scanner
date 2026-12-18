using System.Text.Json;

// The coordinator certifies a decision only after advancing every shadow arm
// whose next market frame precedes the decision. Delayed fills stay queued.
sealed class F3mWalletEvidence
{
    public static readonly int[] Capitals = { 100, 500, 2500 };
    readonly record struct Event(F3mShadowBook Book, string Mode, int Cost, DateTime At, string Kind, double Value);
    readonly PriorityQueue<Event, (DateTime At, long Sequence)> pending = new();
    readonly Dictionary<(DateTime Birth, int Capital), F3mShadowBook> books;
    readonly bool multipleBirths;
    readonly DateTime birth;
    DateTime certified;
    long sequence;

    public F3mWalletEvidence(DateTime birth, IEnumerable<(DateTime Birth, int Capital)>? walletCohorts = null)
    {
        this.birth = birth;
        var cohorts = (walletCohorts ?? Capitals.Select(capital => (birth, capital))).Distinct().ToArray();
        certified = cohorts.Min(cohort => cohort.Birth);
        multipleBirths = cohorts.Any(cohort => cohort.Birth != birth);
        books = cohorts.ToDictionary(cohort => cohort, cohort =>
            new F3mShadowBook($"Y{cohort.Birth.Year}_C{cohort.Capital}", cohort.Birth, cohort.Capital));
    }

    public Cp220GrowthSelector NewMedium() => new(books[(birth, 100)], books.Values);

    public Action<DateTime, string, double> Receive(string mode, int capital, int cost, DateTime? cohortBirth = null)
    {
        if (!books.TryGetValue((cohortBirth ?? birth, capital), out var book)
            || !F3mShadowBook.Modes.Contains(mode, StringComparer.Ordinal)
            || cost is not (1 or 2)) throw new ArgumentException("Invalid Medium shadow wallet identity");
        return (at, kind, value) =>
        {
            if (at.Kind != DateTimeKind.Utc || at < certified || at < book.Birth)
                throw new InvalidOperationException("Late or non-UTC historical wallet event");
            pending.Enqueue(new Event(book, mode, cost, at, kind, value), (at, sequence++));
        };
    }

    public void Certify(DateTime before)
    {
        if (before.Kind != DateTimeKind.Utc || before < certified)
            throw new InvalidOperationException("Invalid Medium wallet evidence watermark");
        while (pending.TryPeek(out var item, out _) && item.At < before)
        {
            pending.Dequeue();
            item.Book.Ingest(item.At, item.Mode, item.Cost, item.Kind, item.Value);
        }
        foreach (var book in books.Values)
            if (before >= book.Birth) book.Advance(before);
        certified = before;
    }

    public void WriteAudit(string path)
    {
        Dictionary<string, int> Marks(F3mShadowBook book) =>
            book.Prior(certified).GroupBy(mark => mark.Mode).ToDictionary(g => g.Key, g => g.Count());
        if (multipleBirths)
        {
            var byBirth = books.Values.Where(book => book.Birth <= certified).Select(book => new
            {
                id = book.Id, birth = book.Birth, capital = book.Capital, events = book.Events, marks = Marks(book)
            });
            File.WriteAllText(path, JsonSerializer.Serialize(new { birth, certified, unpublished = pending.Count, cohorts = byBirth }));
            return;
        }
        var cohorts = books.Values.Select(book => new
        {
            capital = (int)book.Capital, events = book.Events, marks = Marks(book)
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
        var book = evidence.books[(birth, 100)];
        if (book.Events != 2 || book.Prior(day).Length != 0)
            throw new InvalidOperationException("Pending event leaked into the decision");

        evidence.Certify(day.AddSeconds(1));
        var mark = book.Prior(day.AddSeconds(1)).Single(row => row.Mode == "I");
        if (book.Events != 3 || mark.Normal != 110 || mark.Stress != 105)
            throw new InvalidOperationException("Daily mark included same-boundary activity");

        var split = new F3mWalletEvidence(birth, new[] { (birth.AddDays(-1), 100), (birth, 100), (day, 100) });
        split.Receive("I", 100, 1, birth.AddDays(-1))(birth.AddSeconds(-1), "cash", 115);
        split.Receive("I", 100, 2, birth.AddDays(-1))(birth.AddSeconds(-1), "cash", 105);
        split.Certify(birth.AddSeconds(1));
        if (split.books[(birth.AddDays(-1), 100)].Prior(birth.AddSeconds(1)).Single(row => row.Mode == "I").Normal != 115
            || split.books[(day, 100)].Prior(birth.AddSeconds(1)).Length != 0)
            throw new InvalidOperationException("Separate cohort births crossed the evidence watermark");

        try { normal(day, "cash", 20000); }
        catch (InvalidOperationException)
        {
            Console.WriteLine("A7C PASS future exclusion, daily-boundary exclusion and late rejection");
            return;
        }
        throw new InvalidOperationException("Accepted a late shadow wallet event");
    }
}
