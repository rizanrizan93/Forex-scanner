sealed class UnifiedXauEdge
{
    internal readonly record struct Key(string Family, int Side, int Regime);
    internal readonly record struct Evidence(
        Key Contract, DateTime Entry, DateTime Available, double Normal, double Stress);

    sealed class State
    {
        const int Window = 32;
        readonly Queue<Evidence> recent = new(Window);
        bool? allow;

        public bool? Allow => allow;

        public void Observe(Evidence item)
        {
            if (recent.Count == Window)
                recent.Dequeue();
            recent.Enqueue(item);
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
    int cursor;

    public UnifiedXauEdge(IEnumerable<Evidence> input)
    {
        pairs = input.OrderBy(x => x.Available).ThenBy(x => x.Entry).ToArray();
    }

    public bool Allows(Key contract, DateTime decision, bool fallback)
    {
        while (cursor < pairs.Length && pairs[cursor].Available < decision)
        {
            var item = pairs[cursor++];
            if (!history.TryGetValue(item.Contract, out var state))
                history[item.Contract] = state = new State();
            state.Observe(item);
        }
        return history.TryGetValue(contract, out var available) ? available.Allow ?? fallback : fallback;
    }
}
