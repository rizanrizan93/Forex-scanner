static class UnifiedHeadroom
{
    // CP114: research-only isolated change for the archived-geometry selector.
    internal static bool RecoveryEnabled =>
        Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED") == "v9-10512-causal" &&
        Environment.GetEnvironmentVariable("RESEARCH_CP114_RECOVERY") == "1";
    internal static double RecoveryFloor(double drawdown) =>
        .55 - .07 * Math.Clamp((drawdown - .30) / .10, 0, 1);

    internal static bool FitsQualifiedMinimum(double equity, double highWater,
        double openAndReservedRisk, double entryCost, double orderRisk)
    {
        if (!(equity > 0) || !(highWater > 0) ||
            !(openAndReservedRisk >= 0) || !(entryCost >= 0) || !(orderRisk > 0))
            return false;
        double peak = Math.Max(highWater, equity);
        double room = equity - .55 * peak - 1.5 * openAndReservedRisk;
        return equity <= .70 * peak && room > 0 && entryCost + 1.5 * orderRisk <= .5 * room;
    }

    public static double LimitUnits(double equity, double peak, double reservedAndOpenRisk,
        double costPerUnit, double riskPerUnit, double step, double desired,
        bool adaptive = false)
    {
        if (!double.IsFinite(equity) || equity <= 0 || !double.IsFinite(peak) || peak <= 0 ||
            !double.IsFinite(reservedAndOpenRisk) || reservedAndOpenRisk < 0 ||
            !double.IsFinite(costPerUnit) || costPerUnit < 0 ||
            !double.IsFinite(riskPerUnit) || riskPerUnit <= 0 ||
            !double.IsFinite(step) || step <= 0 || !double.IsFinite(desired) || desired <= 0)
            return 0;
        double highWater = Math.Max(peak, equity);
        double currentDrawdown = 1 - equity / highWater;
        double floor = RecoveryEnabled && adaptive ? RecoveryFloor(currentDrawdown) : .55;
        double room = equity - floor * highWater - 1.5 * reservedAndOpenRisk;
        if (!(room > 0))
            return 0;
        double fraction = .5;
        if (adaptive)
        {
            double drawdown = 1 - equity / Math.Max(peak, equity);
            double progress = Math.Clamp((drawdown - .15) / .25, 0, 1);
            fraction -= .38 * progress;
        }
        double units = fraction * room / (costPerUnit + 1.5 * riskPerUnit);
        return Math.Floor(Math.Min(desired, units) / step + 1e-9) * step;
    }
}
