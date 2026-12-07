sealed class UnifiedXauEdge
{
    internal readonly record struct Key(string Family, int Side, int Regime);
    internal readonly record struct Evidence(
        Key Contract, DateTime Entry, DateTime Available, double Normal, double Stress);

    internal static bool DirectionAligned(int side, int regime, int trend, bool preserveVolatileDirection) =>
        side == regime || preserveVolatileDirection && regime == 3 && side == trend;

    sealed class State
    {
        const int Window = 32;
        readonly Queue<Evidence> recent = new(Window);
        readonly PairedGrowthEvidence score = new();
        bool? allow;

        public bool? Allow => allow;
        public int Count => score.Count;
        public DateTime LastAvailable { get; private set; }
        public bool PersistentlyNegative => score.PersistentNegative(.02);

        public bool SupportsReroute(int minimumSamples, DateTime decision) =>
            Count >= minimumSamples && decision - LastAvailable <= TimeSpan.FromDays(90) &&
            score.Score(.02) > 0;

        public (double Score, int Count) RankAtRisk(double risk) =>
            (score.Count == Window ? score.Score(risk) : 0, score.Count);

        public void Observe(Evidence item)
        {
            if (recent.Count == Window)
                recent.Dequeue();
            recent.Enqueue(item);
            score.Add(item.Normal, item.Stress);
            LastAvailable = item.Available;
            if (recent.Count < Window)
                return;

            double normal = 0, stress = 0, recentNormal = 0, recentStress = 0;
            int index = 0;
            foreach (var pair in recent)
            {
                double normalMove = Math.Log(Math.Max(.01, 1 + .02 * pair.Normal));
                double stressMove = Math.Log(Math.Max(.01, 1 + .02 * pair.Stress));
                normal += normalMove;
                stress += stressMove;
                if (index++ >= Window / 2)
                {
                    recentNormal += normalMove;
                    recentStress += stressMove;
                }
            }
            if (Math.Min(normal, stress) > 0 && Math.Min(recentNormal, recentStress) > 0)
                allow = true;
            else if (Math.Min(normal, stress) < 0 && Math.Min(recentNormal, recentStress) < 0)
                allow = false;
        }
    }

    readonly Evidence[] pairs;
    readonly Dictionary<Key, State> history = new();
    readonly Dictionary<(string Family, int Side), State>? pooled;
    int cursor;

    public UnifiedXauEdge(IEnumerable<Evidence> input, bool poolByFamily = false)
    {
        if (poolByFamily)
            pooled = new();
        pairs = input.OrderBy(x => x.Available).ThenBy(x => x.Entry).ToArray();
    }

    public (double Score, int Count) RankAtRisk(Key contract, double risk) =>
        history.TryGetValue(contract, out var entry) ? entry.RankAtRisk(risk) : (0, 0);

    public (double Score, int Count) RankPooledAtRisk(Key contract, double risk) =>
        pooled != null && pooled.TryGetValue((contract.Family,contract.Side),out var entry)
          ? entry.RankAtRisk(risk) : (0, 0);

    void SettleBefore(DateTime decision)
    {
        while (cursor < pairs.Length && pairs[cursor].Available < decision)
        {
            var item = pairs[cursor++];
            if (!history.TryGetValue(item.Contract, out var state))
                history[item.Contract] = state = new State();
            state.Observe(item);
            if (pooled != null)
            {
                var k=(item.Contract.Family,item.Contract.Side);
                if (!pooled.TryGetValue(k,out var shared))
                    pooled[k] = shared = new State();
                shared.Observe(item);
            }
        }
    }

    public bool Qualified(Key contract, DateTime decision, out bool fromPool)
    {
        SettleBefore(decision);
        var (score, count) = RankAtRisk(contract, .02);
        fromPool = count < 32;
        if (fromPool)
            (score, count) = RankPooledAtRisk(contract, .02);
        fromPool = fromPool && count == 32;
        return count == 32 && score > 0;
    }

    public bool Allows(Key contract, DateTime decision, bool fallback) =>
        Allows(contract, decision, fallback, out _);

    public bool HasMaturedPairedLoss(Key contract, DateTime decision)
    {
        SettleBefore(decision);
        if (history.TryGetValue(contract, out var exact) && exact.Count == 32)
            return exact.PersistentlyNegative;

        return pooled != null &&
               pooled.TryGetValue((contract.Family, contract.Side), out var prior) &&
               prior.PersistentlyNegative;
    }

    public bool SupportsReroute(Key contract, DateTime decision, out bool fromPool)
    {
        SettleBefore(decision);
        fromPool = false;
        if (!history.TryGetValue(contract, out var local) || !local.SupportsReroute(8, decision))
            return false;
        if (local.Count == 32)
            return true;
        fromPool = pooled != null &&
            pooled.TryGetValue((contract.Family, contract.Side), out var broader) &&
            broader.SupportsReroute(32, decision);
        return fromPool;
    }

    public bool Allows(Key contract, DateTime decision, bool fallback, out bool fromPool, bool usePool = true)
    {
        SettleBefore(decision);
        fromPool = false;
        history.TryGetValue(contract, out var exact);
        if (exact?.Allow is bool local)
            return local;
        if (usePool && !fallback && (exact?.Count ?? 0) < 32 && pooled != null &&
            pooled.TryGetValue((contract.Family,contract.Side),out var prior) &&
            prior.Allow == true && prior.RankAtRisk(.02).Score > 0)
            fromPool = true;
        return fallback || fromPool;
    }
}
