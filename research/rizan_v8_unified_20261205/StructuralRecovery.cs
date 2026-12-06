using Rizan.V5;

internal enum StructuralRecoveryMode { Off, Headroom, Governor, Unified, Evidence, Fast }

internal sealed class StructuralRecovery
{
    public StructuralRecoveryMode Mode { get; } = ReadMode();
    public bool Active => Mode != StructuralRecoveryMode.Off;
    public double Freeze => Mode is StructuralRecoveryMode.Governor or StructuralRecoveryMode.Unified
        or StructuralRecoveryMode.Evidence or StructuralRecoveryMode.Fast ? .50 : .45;
    public double Halt => Freeze == .50 ? .55 : .50;

    static StructuralRecoveryMode ReadMode() =>
        Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED") switch
        {
            "v9-headroom" => StructuralRecoveryMode.Headroom,
            "v9-governor" => StructuralRecoveryMode.Governor,
            "v9-unified-budget" => StructuralRecoveryMode.Unified,
            "v9-evidence-recovery" => StructuralRecoveryMode.Evidence,
            "v9-fast-recovery" => StructuralRecoveryMode.Fast,
            _ => StructuralRecoveryMode.Off
        };

    public bool Applies(RiskState state, bool evidence) =>
        state.Drawdown >= .30 && (Mode is StructuralRecoveryMode.Headroom or StructuralRecoveryMode.Unified ||
            evidence && Mode is StructuralRecoveryMode.Evidence or StructuralRecoveryMode.Fast);

    public static bool Fits(AccountSnapshot account, RiskState state, double units, double risk,
        double cost, double margin, double symbolRisk, double symbolCap, double marginCap, double freeze, double halt)
    {
        double capital = Math.Min(account.Balance, account.Equity - units * cost);
        double total = 1.5 * (account.OpenRisk + account.ReservedRisk + units * risk);
        double floor = state.Peak * (1 - halt + .02);
        return account.Reconciled && account.FeedHealthy && account.AllProtected && !state.Halted &&
            state.Drawdown < freeze && capital > 0 &&
            account.Equity - units * cost - total >= floor &&
            total <= capital * .10 * .35 &&
            1.5 * (symbolRisk + units * risk) <= capital * Math.Min(.04, symbolCap) * .35 &&
            account.Margin + account.ReservedMargin + units * margin <= capital * Math.Min(.50, marginCap) * .35;
    }

    public double Limit(AccountSnapshot account, RiskState state, double desired, double minimum, double step,
        double risk, double cost, double margin, double symbolRisk, double symbolCap, double marginCap)
    {
        double count = Math.Floor(desired / step + 1e-10);
        if (!double.IsFinite(count) || count < 1 || count > 1e12 || !double.IsFinite(minimum) || minimum <= 0 ||
            step <= 0 || risk <= 0 || cost < 0 || margin <= 0 || symbolRisk < 0 ||
            !Fits(account, state, 0, risk, cost, margin, symbolRisk, symbolCap, marginCap, Freeze, Halt))
            return 0;
        long lo = 0, hi = (long)count;
        while (lo < hi)
        {
            long q = lo + (hi - lo + 1) / 2;
            if (Fits(account, state, q * step, risk, cost, margin, symbolRisk, symbolCap, marginCap, Freeze, Halt))
                lo = q;
            else
                hi = q - 1;
        }
        double result = lo * step;
        return result >= minimum ? result : 0;
    }
}
