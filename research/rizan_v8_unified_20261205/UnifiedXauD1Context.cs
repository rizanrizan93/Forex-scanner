using Rizan.Research.V3;

sealed class UnifiedXauD1Context
{
    readonly HandoffDecision[] marks;
    int cursor;

    public UnifiedXauD1Context(IEnumerable<Row> rows)
    {
        var gate = new D1HandoffGate();
        var decisions = new List<HandoffDecision>();
        DateTime date = default;
        double high = 0, close = 0;
        foreach (var row in rows)
        {
            if (row.At.Date != date)
            {
                if (date != default)
                    decisions.Add(gate.Observe(new(date, high, close), date.AddDays(1)));
                date = row.At.Date;
                high = row.High;
            }
            else
                high = Math.Max(high, row.High);
            close = row.Close;
        }
        // The final observed UTC day has no following market row in this input.
        marks = decisions.ToArray();
    }

    public bool Allowed(DateTime at)
    {
        while (cursor < marks.Length && marks[cursor].AvailableUtc <= at)
            cursor++;
        return cursor > 0 && marks[cursor - 1].Allowed &&
            marks[cursor - 1].AvailableUtc.Date == at.Date;
    }
}
