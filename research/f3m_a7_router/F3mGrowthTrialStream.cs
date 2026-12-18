
static partial class ResearchShadowRouter
{
    sealed class GrowthTrial
    {
        public Candidate Candidate { get; }
        public long Sequence { get; }
        readonly int regime, first;
        readonly bool btc;
        readonly double entry, distance, fee;
        double last;

        public GrowthTrial(Candidate candidate, long sequence, int regime, int first,
            bool btc, double entry, double distance, double fee)
        {
            Candidate = candidate;
            Sequence = sequence;
            this.regime = regime;
            this.first = first;
            this.btc = btc;
            this.entry = entry;
            this.distance = distance;
            this.fee = fee;
        }

        public Outcome? OnClose(Row row, int index, DateTime previousPhysicalMinute)
        {
            var value = Candidate.Side * (row.Open - entry);
            double? result = null;
            if (btc && (row.At.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday
                || row.At.DayOfWeek == DayOfWeek.Friday && row.At.Hour >= 22))
                result = last;
            else if (value <= -distance) result = value;
            else if (value >= distance * Candidate.Tp) result = distance * Candidate.Tp;
            else if (row.At - Candidate.At >= TimeSpan.FromMinutes(Candidate.Hold)) result = value;
            else if (btc && index > first && row.At - previousPhysicalMinute > TimeSpan.FromMinutes(1))
                result = value;
            else
            {
                var worst = Candidate.Side * ((Candidate.Side == 1 ? row.Low : row.High) - entry);
                var best = Candidate.Side * ((Candidate.Side == 1 ? row.High : row.Low) - entry);
                if (worst <= -distance) result = -distance;
                else if (best >= distance * Candidate.Tp) result = distance * Candidate.Tp;
            }

            if (result is not double fill)
            {
                last = Candidate.Side * (row.Close - entry);
                return null;
            }
            var financing = btc ? 0 : entry * .00030 * (row.At.Date - Candidate.At.Date).TotalDays;
            return new Outcome(row.At.AddMinutes(1), (fill - fee - financing) / (distance + fee), regime);
        }
    }

    // The market cursor consumes only closes available at the current decision.
    // Same-close receipts retain their original candidate order for scoring ties.
    sealed class GrowthTrialStream(Data market, bool btc)
    {
        readonly List<GrowthTrial> active = new();
        readonly Dictionary<string, List<(long Sequence, Outcome Result)>> history = new();
        int index;
        long sequence;

        public IEnumerable<Outcome> History(string origin) =>
            history.TryGetValue(origin, out var settled)
                ? settled.OrderBy(item => item.Sequence).Select(item => item.Result)
                : Enumerable.Empty<Outcome>();

        public void Through(DateTime at)
        {
            while (active.Count > 0 && index < market.Rows.Length && market.Rows[index].At < at)
            {
                var row = market.Rows[index];
                var previous = index > 0 ? market.Rows[index - 1].At : default;
                for (int i = active.Count - 1; i >= 0; i--)
                {
                    var trial = active[i];
                    if (trial.OnClose(row, index, previous) is not { } outcome) continue;
                    if (!history.TryGetValue(trial.Candidate.Origin, out var values))
                        history.Add(trial.Candidate.Origin, values = new());
                    values.Add((trial.Sequence, outcome));
                    active.RemoveAt(i);
                }
                index++;
            }
            if (active.Count == 0) index = market.Lower(at);
        }

        public void Open(Candidate candidate, int regime)
        {
            if (index >= market.Rows.Length || market.Rows[index].At != candidate.At
                || !double.IsFinite(candidate.Atr) || candidate.Atr <= 0) return;
            var quote = market.Rows[index];
            var distance = candidate.Sl * candidate.Atr;
            var fee = btc ? .003 * quote.Open : 2 * (Math.Max(quote.Spread, .01) + .10);
            if (distance < 2 * fee) return;
            active.Add(new GrowthTrial(candidate, sequence++, regime, index, btc, quote.Open, distance, fee));
        }
    }
}
