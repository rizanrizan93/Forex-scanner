using cAlgo.API;

enum UnifiedArm { Off, Fixed, Adaptive, Persistent, Concurrent, Configuration, FixedRecovery, ConfigurationRecovery, ConfigurationMean, XauBasketFixed, XauBasketConcurrent, ThreeAssetBasket, FixedHeadroom, ThreeAssetHeadroom, ThreeAssetRegime, ThreeAssetSizing, ThreeAssetCompound, ThreeAssetEur, ThreeAssetPersistence, GrowthStatic08, GrowthFast10, BtcRecoveredLow, XauMaturedEdge, CrossModuleRank, DrawdownHeadroom, RankWithHeadroom, R8CausalSweep, R8QualifiedRank, RankMinlotRecovery, RankDefensiveEdge, RankXauNativeRecovery, RankJointBudget, RankOccupancy, RankCp51Compound, RankOccupancyOnly, RankPooledRegime, RankXauDownsideGuard, RankV4Contract, RankV4ContractRisk, RankXauIntermarket, RankFrictionAware, V9Structural, V9Cp17bDonor, V9Cp17bNative, V9ArchivedGeometry, V9XauOffControl, V9XauQualified, V9SwingCalendarFree, V9SwingOriginalRouter, V9Smc250, V9R12Growth, V9SwingHold, V9DisplacementFull, V9D1756, V9VintageYield, V9VintageYieldNews, V9VintageConfirm }

readonly record struct ModuleKey(int Symbol, int Family);
readonly record struct SeedGeometry(
    double Entry, double Stop, double Target, DateTime Expires, double PerRisk,
    double EntryCost, int Side);

readonly record struct UnifiedTradeIntent(
    ModuleKey Module, int SlIndex, int TpIndex, int HoldIndex, int RiskIndex,
    DateTime SignalTime, DateTime DecisionTime, SeedGeometry Geometry,
    double EstimatedMargin, double EstimatedStressedLoss, double RequestedUnits,
    double GrowthScore, int MaturedSamples, bool Recovery = false, bool XauBasket = false,
    bool BtcBasket = false, bool EurBasket = false, bool StructuralEvidence = false,
    bool ExpandedXauChildren = false, bool RestoredDirectional = false);

sealed class PairedGrowthEvidence
{
    readonly Queue<(double Normal, double Stress)> history = new();
    public int Count => history.Count;

    public void Add(double normal, double stress)
    {
        if (!double.IsFinite(normal) || !double.IsFinite(stress))
            throw new InvalidOperationException("UNIFIED_NONFINITE_EVIDENCE");
        if (history.Count == 32)
            history.Dequeue();
        history.Enqueue((normal, stress));
    }

    public double Score(double risk, bool penalizeUncertainty = true) =>
        Math.Min(CostScore(risk, false, penalizeUncertainty ? -1 : 0),
            CostScore(risk, true, penalizeUncertainty ? -1 : 0));

    public bool PersistentNegative(double risk) => Count == 32 &&
        CostScore(risk, false, 1.645) < 0 && CostScore(risk, true, 1.645) < 0;

    public bool BothNegativeMeans(double risk) => Count == 32 &&
        CostScore(risk, false, 0) < 0 && CostScore(risk, true, 0) < 0;

    // CP80: shared production-path research helper; no upward sizing and no sparse-evidence change.
    public int Cp80SelectRisk(System.Collections.Generic.IReadOnlyList<double> risks, int original, double scale)
    {
        if (Count != 32 || !double.IsFinite(scale) || scale <= 0)
            return original;
        double best = Score(risks[original] * scale);
        int selected = original;
        for (int option = 0; option < risks.Count; option++)
        {
            if (!(risks[option] < risks[original]))
                continue;
            double next = Score(risks[option] * scale);
            if (next > best)
                (selected, best) = (option, next);
        }
        return selected;
    }

    double CostScore(double risk, bool stressed, double uncertaintyMultiplier)
    {
        double mean = 0, squared = 0;
        int n = 0;
        foreach (var pair in history)
        {
            double factor = 1 + risk * (stressed ? pair.Stress : pair.Normal);
            if (!(factor > 0))
                return double.NegativeInfinity;
            double growth = Math.Log(factor);
            double delta = growth - mean;
            mean += delta / ++n;
            squared += delta * (growth - mean);
        }
        return n < 2 ? 0 : mean + uncertaintyMultiplier * Math.Sqrt(Math.Max(0, squared) / (n * (n - 1)));
    }
}

sealed class ShadowLeg(SeedGeometry geometry, int symbol, double cost)
{
    public double? NetR { get; private set; }

    public void Observe(Row row)
    {
        if (NetR.HasValue)
            return;
        int side = geometry.Side;
        double offset = side < 0 ? row.Spread : 0;
        double open = row.Open + offset;
        double worst = (side > 0 ? row.Low : row.High) + offset;
        double best = (side > 0 ? row.High : row.Low) + offset;
        double exit;
        if (row.At >= geometry.Expires)
            exit = open;
        else if (side * (worst - geometry.Stop) <= 0)
            exit = side * (open - geometry.Stop) <= 0 ? open : geometry.Stop;
        else if (side * (best - geometry.Target) >= 0)
            exit = geometry.Target;
        else
            return;

        double slip = (symbol == 0 ? .00001 : .05) * cost;
        double fees = (symbol == 0 ? .00003 : .03) * cost * 2;
        NetR = (side * (exit - geometry.Entry) - slip - fees) / geometry.PerRisk;
    }
}

sealed class ShadowPair(Data data, int next, ShadowLeg normal, ShadowLeg stress)
{
    int nextBar = next;

    public bool Advance(DateTime decision, out double normalR, out double stressR)
    {
        while (nextBar < data.Rows.Length && data.Rows[nextBar].At.AddMinutes(1) < decision)
        {
            var row = data.Rows[nextBar++];
            normal.Observe(row);
            stress.Observe(row);
            if (normal.NetR is double n && stress.NetR is double s)
            {
                normalR = n;
                stressR = s;
                return true;
            }
        }
        normalR = stressR = 0;
        return false;
    }
}

sealed partial class SeedController
{
    readonly UnifiedArm unifiedArm = ReadUnifiedArm();
    readonly Dictionary<ModuleKey, PairedGrowthEvidence> evidence = new();
    readonly Dictionary<(ModuleKey Module, int Side), ShadowPair> shadows = new();
    readonly Dictionary<(ModuleKey Module, int Side), PairedGrowthEvidence> directionalEvidence = new();
    readonly List<string> directionalRestoredFills = new();
    readonly Dictionary<long, UnifiedTradeIntent> owners = new();
    readonly Dictionary<int, DateTime> cooldown = new();
    readonly Dictionary<int, int> lastFamily = new();
    readonly Dictionary<int, (DateTime Date, int Count)> daily = new();
    readonly Dictionary<string, int> unifiedCounters = new();
    readonly string? cp80Risk = Environment.GetEnvironmentVariable("RESEARCH_CP80_LOSS_BUDGET");
    readonly string? cp83DailyQuota = Environment.GetEnvironmentVariable("RESEARCH_CP83_DAILY_QUOTA");
    readonly bool cp84DirectionalVeto = Environment.GetEnvironmentVariable("RESEARCH_CP84_DIRECTIONAL_VETO") == "1";
    readonly string? cp85MinimumHeadroom = Environment.GetEnvironmentVariable("RESEARCH_CP85_MINIMUM_HEADROOM");
    readonly bool cp86DefensiveEur = Environment.GetEnvironmentVariable("RESEARCH_CP86_DEFENSIVE_EUR") == "1";
    readonly Dictionary<int, Queue<(DateTime Closed, double NetR)>> cp80Settled = new();
    int maximumPositions, switches;
    DateTime donorDailyDate;
    int donorDailyAttempts;

    bool UnifiedRecoveryExperiment => unifiedArm is UnifiedArm.RankMinlotRecovery or UnifiedArm.RankDefensiveEdge;

    public bool Cp17bNativeIntake => unifiedArm == UnifiedArm.V9Cp17bNative;
    public bool Cp80SharedBudget => cp80Risk == "shared";

    public double Cp80NativeScale(string symbol, double equity, DateTime at)
    {
        int index = symbol switch { "EURUSD" => 0, "XAUUSD" => 1, _ => -1 };
        return Cp80Scale(index, equity, at);
    }

    double Cp80Scale(int symbol, double equity, DateTime at) =>
        cp80Settled.TryGetValue(symbol, out var history)
            ? EarlyLossScale(history, equity, peak, at)
            : 1;

    internal static double EarlyLossScale(IEnumerable<(DateTime Closed, double NetR)> history,
        double equity, double highWater, DateTime at)
    {
        if (!(highWater > 0) || !(equity > 0))
            return 1;
        double drawdown = Math.Clamp(1 - equity / highWater, 0, 1);
        if (drawdown <= .08)
            return 1;
        var cutoff = at.AddDays(-30);
        var outcomes = history.Where(x => x.Closed >= cutoff && x.Closed < at).TakeLast(8).ToArray();
        if (outcomes.Length < 8 || outcomes.Count(x => x.NetR < 0) < 5 || outcomes.Sum(x => x.NetR) >= 0)
            return 1;
        return 1 - .50 * Math.Clamp((drawdown - .08) / .12, 0, 1);
    }
    public bool XauVintageEnabled => unifiedArm is UnifiedArm.V9VintageYield or UnifiedArm.V9VintageYieldNews or UnifiedArm.V9VintageConfirm;
    public bool XauVintageConfirmation => unifiedArm == UnifiedArm.V9VintageConfirm;
    public bool XauVintageCalendar => unifiedArm == UnifiedArm.V9VintageYieldNews;
    public bool D1RecoveryContext => unifiedArm == UnifiedArm.V9D1756;
    public bool PreserveV4SwingRouter => unifiedArm == UnifiedArm.V9SwingOriginalRouter;
    bool Smc250Donor => unifiedArm == UnifiedArm.V9Smc250;
    bool RecoverV4Swing => XauVintageEnabled || unifiedArm is UnifiedArm.V9SwingCalendarFree or UnifiedArm.V9SwingOriginalRouter or UnifiedArm.V9R12Growth or UnifiedArm.V9SwingHold or UnifiedArm.V9DisplacementFull or UnifiedArm.V9D1756;
    public bool XauOffControl => unifiedArm == UnifiedArm.V9XauOffControl;
    public bool QualifiedXauIntake => unifiedArm == UnifiedArm.V9XauQualified;
    bool ArchivedGeometry => unifiedArm == UnifiedArm.V9ArchivedGeometry;
    bool Cp17bRiskTape => unifiedArm is UnifiedArm.V9Cp17bDonor or UnifiedArm.V9Cp17bNative;
    readonly string? cp80SeedPolicy = Environment.GetEnvironmentVariable("RESEARCH_CP80_SEED_POLICY");
    public bool StructuralMode => unifiedArm == UnifiedArm.V9Structural;
    public bool StructuralEvidenceEnabled => StructuralMode || cp85MinimumHeadroom != null;
    public bool NativeXauRecoveryEnabled => unifiedArm == UnifiedArm.RankXauNativeRecovery;
    public bool IntermarketXauEnabled => unifiedArm == UnifiedArm.RankXauIntermarket;
    public bool PooledRegimeEnabled => unifiedArm is UnifiedArm.RankPooledRegime or UnifiedArm.RankXauIntermarket;
    bool RankOccupancyEnabled => unifiedArm is UnifiedArm.RankOccupancy or UnifiedArm.RankOccupancyOnly;
    bool InheritRankHeadroom => ArchivedGeometry || Cp17bRiskTape || XauOffControl || QualifiedXauIntake || RecoverV4Swing || Smc250Donor ||
        UnifiedRecoveryExperiment || NativeXauRecoveryEnabled || PooledRegimeEnabled ||
        unifiedArm is UnifiedArm.RankJointBudget or UnifiedArm.RankOccupancy or UnifiedArm.RankCp51Compound or UnifiedArm.RankOccupancyOnly or UnifiedArm.RankXauDownsideGuard or UnifiedArm.RankV4Contract or UnifiedArm.RankV4ContractRisk or UnifiedArm.RankFrictionAware or UnifiedArm.V9Structural;

    public bool UnifiedEnabled => unifiedArm != UnifiedArm.Off;
    public bool XauBasketEnabled => InheritRankHeadroom || unifiedArm is UnifiedArm.XauBasketFixed or UnifiedArm.XauBasketConcurrent or UnifiedArm.ThreeAssetBasket or UnifiedArm.ThreeAssetHeadroom or UnifiedArm.ThreeAssetRegime or UnifiedArm.ThreeAssetSizing or UnifiedArm.ThreeAssetCompound or UnifiedArm.ThreeAssetEur or UnifiedArm.ThreeAssetPersistence or UnifiedArm.GrowthStatic08 or UnifiedArm.GrowthFast10 or UnifiedArm.BtcRecoveredLow or UnifiedArm.XauMaturedEdge or UnifiedArm.CrossModuleRank or UnifiedArm.DrawdownHeadroom or UnifiedArm.RankWithHeadroom or UnifiedArm.R8CausalSweep or UnifiedArm.R8QualifiedRank;
    public bool BtcBasketEnabled => InheritRankHeadroom || unifiedArm is UnifiedArm.ThreeAssetBasket or UnifiedArm.ThreeAssetHeadroom or UnifiedArm.ThreeAssetRegime or UnifiedArm.ThreeAssetSizing or UnifiedArm.ThreeAssetCompound or UnifiedArm.ThreeAssetEur or UnifiedArm.ThreeAssetPersistence or UnifiedArm.GrowthStatic08 or UnifiedArm.GrowthFast10 or UnifiedArm.BtcRecoveredLow or UnifiedArm.XauMaturedEdge or UnifiedArm.CrossModuleRank or UnifiedArm.DrawdownHeadroom or UnifiedArm.RankWithHeadroom or UnifiedArm.R8CausalSweep or UnifiedArm.R8QualifiedRank;
    public bool XauRegimeEnabled => InheritRankHeadroom || unifiedArm is UnifiedArm.ThreeAssetRegime or UnifiedArm.ThreeAssetSizing or UnifiedArm.ThreeAssetCompound or UnifiedArm.ThreeAssetEur or UnifiedArm.ThreeAssetPersistence or UnifiedArm.GrowthStatic08 or UnifiedArm.GrowthFast10 or UnifiedArm.BtcRecoveredLow or UnifiedArm.XauMaturedEdge or UnifiedArm.CrossModuleRank or UnifiedArm.DrawdownHeadroom or UnifiedArm.RankWithHeadroom or UnifiedArm.R8CausalSweep or UnifiedArm.R8QualifiedRank;
    bool SeedSizingExperiment => InheritRankHeadroom || unifiedArm is UnifiedArm.ThreeAssetSizing or UnifiedArm.ThreeAssetCompound or UnifiedArm.ThreeAssetEur or UnifiedArm.ThreeAssetPersistence or UnifiedArm.GrowthStatic08 or UnifiedArm.GrowthFast10 or UnifiedArm.BtcRecoveredLow or UnifiedArm.XauMaturedEdge or UnifiedArm.CrossModuleRank or UnifiedArm.DrawdownHeadroom or UnifiedArm.RankWithHeadroom or UnifiedArm.R8CausalSweep or UnifiedArm.R8QualifiedRank;
    readonly string? cp91BasketAdmission = Environment.GetEnvironmentVariable("RESEARCH_CP91_BASKET_ADMISSION");
    readonly bool cp90NeutralRisk = Environment.GetEnvironmentVariable("RESEARCH_CP90_NEUTRAL_RISK") == "1";
    bool CompoundingExperiment => unifiedArm == UnifiedArm.ThreeAssetCompound;
    public bool EurBasketEnabled => unifiedArm == UnifiedArm.ThreeAssetEur;
    bool PersistenceExperiment => InheritRankHeadroom || unifiedArm is UnifiedArm.ThreeAssetPersistence or UnifiedArm.GrowthStatic08 or UnifiedArm.GrowthFast10 or UnifiedArm.BtcRecoveredLow or UnifiedArm.XauMaturedEdge or UnifiedArm.CrossModuleRank or UnifiedArm.DrawdownHeadroom or UnifiedArm.RankWithHeadroom or UnifiedArm.R8CausalSweep or UnifiedArm.R8QualifiedRank;
    public Func<bool>? EurBasketBusy { get; set; }
    public Func<bool>? EurBasketPending { get; set; }
    public Action<DateTime, string>? XauAllocationAudit { get; set; }
    public Func<string, string, bool>? OwnsEurBasketOrder { get; set; }
    public Func<string, string, bool>? IsCurrentEurBasketOrder { get; set; }
    bool UseShadowEvidence => !FixedOrder || SeedSizingExperiment;
    public bool XauEdgeEnabled => InheritRankHeadroom || unifiedArm is UnifiedArm.XauMaturedEdge or UnifiedArm.CrossModuleRank or UnifiedArm.DrawdownHeadroom or UnifiedArm.RankWithHeadroom or UnifiedArm.R8CausalSweep or UnifiedArm.R8QualifiedRank;
    public bool EvidenceRankEnabled => InheritRankHeadroom || unifiedArm is UnifiedArm.CrossModuleRank or UnifiedArm.RankWithHeadroom or UnifiedArm.R8QualifiedRank;
    public void RecordXauEvidenceOverride(bool allow) =>
        Bump(allow ? "XauPairedEdgeRestored" : "XauPairedEdgeDeclined");
    public void RecordXauIntermarketReject() => Bump("XauSparseRegimeIntermarketRejected");
    public void RecordXauPooledAdmission() => Bump("XauSparseRegimePooledAdmission");
    public void RecordXauVintageAdmission(bool allowed) =>
        Bump(allowed ? "XauVintageIncumbentAllowed" : "XauVintageIncumbentRejected");
    public void RecordXauVintagePriceVote(bool allowed) =>
        Bump(allowed ? "XauVintageConfirmedByPrice" : "XauVintageRejectedByPrice");
    public void RecordD1GrowthAdmission(bool allowed) =>
        Bump(allowed ? "D1756IncumbentAllowed" : "D1756IncumbentRejected");
    public void RecordXauRegimeReject() => Bump("XauMarketRegimeRejected");
    public void RecordCp17bXauPairedLoss(bool blocked) =>
        Bump(blocked ? "Cp17bXauPairedLossBlocked" : "Cp17bXauPairedLossClear");
    public void RecordCp79VolatileTrend(bool allowed) =>
        Bump(allowed ? "Cp79VolatileTrendAllowed" : "Cp79VolatileTrendRejected");
    readonly HashSet<long> cp81RestoredXauSignals = new();
    public void RecordCp81RestoredXauSignal(DateTime at) => cp81RestoredXauSignals.Add(at.Ticks);
    public void RecordXauExpandedChildren(string status) => Bump("XauExpandedChildren" + status);
    public void RecordXauProtectedAdd(string status, int count)
    {
        string key = "XauProtectedAdd" + status;
        unifiedCounters[key] = checked(unifiedCounters.GetValueOrDefault(key) + count);
    }
    public Func<bool>? BtcBasketPending { get; set; }
    public Func<string, string, bool>? OwnsBtcBasketOrder { get; set; }
    public Func<string, string, bool>? IsCurrentBtcBasketOrder { get; set; }
    public Func<bool>? XauBasketBusy { get; set; }
    public Func<bool>? XauBasketPending { get; set; }
    public Func<string, string, bool>? OwnsXauBasketOrder { get; set; }
    public Func<string, string, bool>? IsCurrentXauBasketOrder { get; set; }
    public bool OwnsSeedPosition(long id) => owners.ContainsKey(id);
    bool FixedOrder => unifiedArm is UnifiedArm.Fixed or UnifiedArm.FixedRecovery or UnifiedArm.FixedHeadroom || XauBasketEnabled;
    bool RecoveryEnabled => unifiedArm is UnifiedArm.FixedRecovery or UnifiedArm.ConfigurationRecovery;
    bool DynamicSizing => unifiedArm is UnifiedArm.Configuration or UnifiedArm.ConfigurationRecovery or UnifiedArm.ConfigurationMean;
    bool ConcurrentPositions => InheritRankHeadroom || DynamicSizing || unifiedArm is UnifiedArm.Concurrent or UnifiedArm.XauBasketConcurrent or UnifiedArm.ThreeAssetBasket or UnifiedArm.ThreeAssetHeadroom or UnifiedArm.ThreeAssetRegime or UnifiedArm.ThreeAssetSizing or UnifiedArm.ThreeAssetCompound or UnifiedArm.ThreeAssetEur or UnifiedArm.ThreeAssetPersistence or UnifiedArm.GrowthStatic08 or UnifiedArm.GrowthFast10 or UnifiedArm.BtcRecoveredLow or UnifiedArm.XauMaturedEdge or UnifiedArm.CrossModuleRank or UnifiedArm.DrawdownHeadroom or UnifiedArm.RankWithHeadroom or UnifiedArm.R8CausalSweep or UnifiedArm.R8QualifiedRank;
    bool IncumbentPreference => ConcurrentPositions || unifiedArm == UnifiedArm.Persistent;

    static UnifiedArm ReadUnifiedArm()
    {
        string? value = Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED");
        if (string.IsNullOrEmpty(value))
            return UnifiedArm.Off;
        return value switch
        {
            "fixed" => UnifiedArm.Fixed,
            "adaptive" => UnifiedArm.Adaptive,
            "persistent" => UnifiedArm.Persistent,
            "concurrent" => UnifiedArm.Concurrent,
            "configuration" => UnifiedArm.Configuration,
            "fixed-recovery" => UnifiedArm.FixedRecovery,
            "configuration-recovery" => UnifiedArm.ConfigurationRecovery,
            "configuration-mean" => UnifiedArm.ConfigurationMean,
            "xau-basket-fixed" => UnifiedArm.XauBasketFixed,
            "xau-basket-concurrent" => UnifiedArm.XauBasketConcurrent,
            "three-asset-basket" => UnifiedArm.ThreeAssetBasket,
            "three-asset-headroom" => UnifiedArm.ThreeAssetHeadroom,
            "three-asset-regime" => UnifiedArm.ThreeAssetRegime,
            "three-asset-sizing" => UnifiedArm.ThreeAssetSizing,
            "three-asset-compound" => UnifiedArm.ThreeAssetCompound,
            "three-asset-eur" => UnifiedArm.ThreeAssetEur,
            "three-asset-persistence" => UnifiedArm.ThreeAssetPersistence,
            "growth-static08" => UnifiedArm.GrowthStatic08,
            "growth-fast10" => UnifiedArm.GrowthFast10,
            "btc-recovered-low" => UnifiedArm.BtcRecoveredLow,
            "xau-matured-edge" => UnifiedArm.XauMaturedEdge,
            "cross-module-rank" => UnifiedArm.CrossModuleRank,
            "drawdown-headroom" => UnifiedArm.DrawdownHeadroom,
            "rank-with-headroom" => UnifiedArm.RankWithHeadroom,
            "r8-causal-sweep" => UnifiedArm.R8CausalSweep,
            "r8-qualified-rank" => UnifiedArm.R8QualifiedRank,
            "rank-minlot-recovery" => UnifiedArm.RankMinlotRecovery,
            "rank-defensive-edge" => UnifiedArm.RankDefensiveEdge,
            "rank-xau-native-recovery" => UnifiedArm.RankXauNativeRecovery,
            "rank-joint-budget" => UnifiedArm.RankJointBudget,
            "rank-occupancy" => UnifiedArm.RankOccupancy,
            "rank-cp51-compound" => UnifiedArm.RankCp51Compound,
            "rank-occupancy-only" => UnifiedArm.RankOccupancyOnly,
            "rank-pooled-regime" => UnifiedArm.RankPooledRegime,
            "rank-xau-downside-guard" => UnifiedArm.RankXauDownsideGuard,
            "rank-v4-contract" => UnifiedArm.RankV4Contract,
            "rank-v4-contract-risk" => UnifiedArm.RankV4ContractRisk,
            "rank-xau-intermarket" => UnifiedArm.RankXauIntermarket,
            "rank-friction-aware" => UnifiedArm.RankFrictionAware,
            "v9-cp17b-donor" => UnifiedArm.V9Cp17bDonor,
            "v9-cp17b-native" => UnifiedArm.V9Cp17bNative,
            "v9-10512-causal" => UnifiedArm.V9ArchivedGeometry,
            "v9-xau-off-control" => UnifiedArm.V9XauOffControl,
            "v9-xau-qualified" => UnifiedArm.V9XauQualified,
            "v9-v4-swing-calendar-free" => UnifiedArm.V9SwingCalendarFree,
            "v9-v4-swing-original-router" => UnifiedArm.V9SwingOriginalRouter,
            "v9-smc250" => UnifiedArm.V9Smc250,
            "v9-r12-growth" => UnifiedArm.V9R12Growth,
            "v9-xau-swing-hold" => UnifiedArm.V9SwingHold,
            "v9-xau-displacement-full" => UnifiedArm.V9DisplacementFull,
            "v9-xau-d1-756-regime" => UnifiedArm.V9D1756,
            "v9-xau-vintage-yield" => UnifiedArm.V9VintageYield,
            "v9-xau-vintage-yield-news" => UnifiedArm.V9VintageYieldNews,
            "v9-xau-vintage-confirm" => UnifiedArm.V9VintageConfirm,
            "v9-headroom" or "v9-governor" or "v9-unified-budget" or "v9-evidence-recovery" or "v9-fast-recovery" => UnifiedArm.V9Structural,
            "fixed-headroom" => UnifiedArm.FixedHeadroom,
            _ => throw new ArgumentException("UNKNOWN_UNIFIED_RESEARCH_ARM")
        };
    }

    public void ValidateUnifiedScope()
    {
        if (cp91BasketAdmission != null && (!cp90NeutralRisk || cp91BasketAdmission is not ("fills" or "evidence") || cp83DailyQuota != null))
            throw new InvalidOperationException("CP91_RESEARCH_SCOPE");
        if (cp90NeutralRisk && unifiedArm != UnifiedArm.RankFrictionAware)
            throw new InvalidOperationException("CP90_RESEARCH_SCOPE");
        if (cp83DailyQuota != null &&
            (unifiedArm != UnifiedArm.V9Cp17bDonor || cp80SeedPolicy != "veto" ||
             cp83DailyQuota is not ("fills" or "off")))
            throw new InvalidOperationException("CP83_DAILY_QUOTA_SCOPE");
        if (cp84DirectionalVeto &&
            (unifiedArm != UnifiedArm.V9Cp17bDonor || cp80SeedPolicy != "veto" || cp83DailyQuota != null))
            throw new InvalidOperationException("CP84_DIRECTIONAL_VETO_SCOPE");
        if (cp85MinimumHeadroom != null &&
            (unifiedArm != UnifiedArm.V9Cp17bDonor || cp80SeedPolicy != "veto" ||
             cp85MinimumHeadroom is not ("floor" or "reserve")))
            throw new InvalidOperationException("CP85_MINIMUM_HEADROOM_SCOPE");
        if (cp86DefensiveEur && (unifiedArm != UnifiedArm.V9Cp17bDonor || cp80SeedPolicy != "veto" ||
            cp85MinimumHeadroom != null || cp84DirectionalVeto || cp83DailyQuota != null))
            throw new InvalidOperationException("CP86_DEFENSIVE_EUR_SCOPE");
        if (!UnifiedEnabled)
            return;
        if (c == null || !c.SeedOnly || c.HandoffGate != "off" ||
            c.Universe != 4 || c.Base != 40057 || c.Modules == null ||
            host.V5Gate == null || !V5ReplayGate.GrowthEnabled ||
            global::Rizan.V5.DiagnosticWallet.Initial != 100)
            throw new InvalidOperationException("UNIFIED_RESEARCH_SCOPE");
    }

    void Bump(string reason) =>
        unifiedCounters[reason] = unifiedCounters.GetValueOrDefault(reason) + 1;

    SeedGeometry? Geometry(SeedPoint point, SeedModule module, double bid, double ask, double cost)
    {
        int side = point.Side;
        if (side * (bid - point.Anchor) <= 0)
            return null;
        double spread = ask - bid;
        double slip = Slip(point.Symbol, bid, cost);
        double entry = (side > 0 ? ask : bid) + side * slip;
        double anchor = point.Anchor + (side < 0 ? spread : 0);
        double distance = Math.Max(
            Math.Max(Stops[module.Sl] * point.Atr, side * (entry - anchor)),
            point.Symbol == 0 ? .00005 : .5);
        double target = entry + side * Targets[module.Tp] * distance;
        double stop = entry - side * distance;
        double entryFee = Fee(point.Symbol, entry, cost);
        double exitFee = Fee(point.Symbol, target, cost);
        double perRisk = distance + entryFee + exitFee + slip;
        if ((Targets[module.Tp] * distance - entryFee - exitFee - slip) / perRisk < .8)
            return null;
        DateTime expires = point.At.AddMinutes(Holds[module.Hold]);
        if (expires > point.At.Date.AddHours(20))
            expires = point.At.Date.AddHours(20);
        return new(entry, stop, target, expires, perRisk, spread + slip + entryFee, side);
    }

    (int Risk, double Score, int Count) SelectRisk(ModuleKey key, int original, double scale)
    {
        evidence.TryGetValue(key, out var stats);
        int count = stats?.Count ?? 0;
        if (cp90NeutralRisk)
        {
            // Uniform cold-start prior. Escalate only on matured paired evidence.
            if (original != 0)
                throw new InvalidOperationException("CP90_NONNEUTRAL_PRIOR");
            if (stats == null || count < 32)
                return (0, 0d, count);
            int selected = 0;
            double best = stats.Score(Risks[0] * scale);
            for (int option = 1; option < 4; option++)
            {
                double next = stats.Score(Risks[option] * scale);
                if (next > 0 && next > best)
                    (selected, best) = (option, next);
            }
            Bump("Cp90MaturedRisk:" + selected);
            return (selected, best, count);
        }
        if (!UseShadowEvidence || stats == null || count < 16)
            return (original, 0, count);

        int chosen = original;
        bool penalizeUncertainty = !SeedSizingExperiment;
        double score = stats.Score(Risks[original] * scale, penalizeUncertainty);
        if (DynamicSizing || SeedSizingExperiment)
        {
            for (int option = 0; option < original; option++)
            {
                double next = stats.Score(Risks[option] * scale, penalizeUncertainty);
                if (next > score)
                    (chosen, score) = (option, next);
            }
        }
        if (CompoundingExperiment && count == 32 && original < 3)
        {
            int higher = original + 1;
            double allocation = Risks[higher] * scale;
            double higherScore = stats.Score(allocation, penalizeUncertainty: false);
            if (higherScore > score && stats.Score(allocation) > 0)
                (chosen, score) = (higher, higherScore);
        }
        return (chosen, score, count);
    }

    public void EnterUnified(DateTime at, bool hasEur, bool hasXau, Data eur, Data xau,
        UnifiedTradeIntent? basket = null, UnifiedTradeIntent? btc = null, UnifiedTradeIntent? eurBasket = null,
        Func<UnifiedTradeIntent, bool>? commitBasket = null)
    {
        if (!tape.TryGetValue(at, out var points) && basket == null && btc == null && eurBasket == null)
            return;

        DateTime decision = host.Server.TimeInUtc;
        if (UseShadowEvidence)
        {
            foreach (var (key, shadow) in shadows.ToArray())
            {
                if (!shadow.Advance(decision, out double normal, out double stress))
                    continue;
                PairedGrowthEvidence stats;
                if (key.Side == 0)
                {
                    if (!evidence.TryGetValue(key.Module, out stats!))
                        evidence.Add(key.Module, stats = new());
                }
                else if (!directionalEvidence.TryGetValue(key, out stats!))
                    directionalEvidence.Add(key, stats = new());
                stats.Add(normal, stress);
                shadows.Remove(key);
                Bump(key.Side == 0 ? "SettledShadowPairs" : "Cp84DirectionalPairsSettled");
            }
        }

        if (host.PendingOrders.Count != 0 ||
            host.Positions.Any(position => !owners.ContainsKey(position.Id) &&
                !(IsCurrentXauBasketOrder?.Invoke(position.SymbolName, position.Label) ?? false) &&
                !(IsCurrentBtcBasketOrder?.Invoke(position.SymbolName, position.Label) ?? false) &&
                !(IsCurrentEurBasketOrder?.Invoke(position.SymbolName, position.Label) ?? false)))
            throw new InvalidOperationException("UNIFIED_UNRECONCILED_WALLET");
        if (!host.PortfolioReady)
        {
            if (!XauBasketEnabled)
                throw new InvalidOperationException("UNIFIED_UNRECONCILED_WALLET");
            Bump("BasketTransportNotReady");
            if (basket.HasValue)
                XauAllocationAudit?.Invoke(at, "transport-not-ready");
            return;
        }
        double reference = Math.Min(host.Account.Balance, host.Account.Equity);
        double scale = c!.GuardStart > 0 && (peak - host.Account.Equity) / peak >= c.GuardStart
            ? c.GuardFactor : 1;

        var intents = new List<UnifiedTradeIntent>();
        if (basket is UnifiedTradeIntent proposal)
        {
            intents.Add(proposal);
            Bump("XauBasketProposals");
        }
        if (btc is UnifiedTradeIntent btcProposal)
        {
            intents.Add(btcProposal);
            Bump("BtcBasketProposals");
        }
        if (eurBasket is UnifiedTradeIntent eurProposal)
        {
            intents.Add(eurProposal);
            Bump("EurBasketProposals");
        }
        foreach (var point in (points ?? Enumerable.Empty<SeedPoint>()).Distinct().OrderBy(p => p.Symbol).ThenBy(p => p.Trend)
                     .ThenBy(p => p.Side).ThenBy(p => p.Atr).ThenBy(p => p.Anchor))
        {
            if (point.Symbol == 0 ? !hasEur : !hasXau)
                continue;
            var sym = host.Symbols.GetSymbol(Symbols[point.Symbol]);
            if (!sym.MarketHours.IsOpened(decision))
                continue;
            var module = modules[point.Trend >> 8];
            int family = ArchivedGeometry ? (module.Id - 2000) / 100 :
                Cp17bRiskTape ? (module.Id - 1000) / 10 : module.Id;
            var key = new ModuleKey(point.Symbol, family);
            var geometry = Geometry(point, module, sym.Bid, sym.Ask, friction);
            if (geometry == null)
                continue;

            var pooledKey = (key, 0);
            var directionalKey = (key, point.Side);
            bool startPooled = UseShadowEvidence && !shadows.ContainsKey(pooledKey);
            bool startDirectional = cp84DirectionalVeto && !shadows.ContainsKey(directionalKey);
            if (startPooled || startDirectional)
            {
                var normal = Geometry(point, module, sym.Bid, sym.Ask, 1);
                var stress = Geometry(point, module, sym.Bid, sym.Ask, 2);
                if (normal is SeedGeometry n && stress is SeedGeometry s)
                {
                    var data = point.Symbol == 0 ? eur : xau;
                    int next = data.Lower(decision);
                    if (startPooled)
                    {
                        shadows.Add(pooledKey, new(data, next, new(n, point.Symbol, 1), new(s, point.Symbol, 2)));
                        Bump("StartedShadowPairs");
                    }
                    if (startDirectional)
                        shadows.Add(directionalKey, new(data, next, new(n, point.Symbol, 1), new(s, point.Symbol, 2)));
                }
            }

            var (riskIndex, score, observations) = (Cp17bRiskTape || ArchivedGeometry)
                ? (module.Risk, 0d, evidence.TryGetValue(key, out var known) ? known.Count : 0)
                : SelectRisk(key, module.Risk, scale);
            bool restoredDirectional = false;
            // CP80 research-only: preserve future basket capacity by adapting SOURCE15
            // risk before global drawdown freezes it. Only settled paired outcomes are read.
            if (unifiedArm == UnifiedArm.V9Cp17bDonor &&
                (cp80SeedPolicy == "rank" || cp80SeedPolicy == "veto") &&
                evidence.TryGetValue(key, out var cp80Evidence) && cp80Evidence.Count == 32)
            {
                Bump("Cp80SeedMatured:" + point.Symbol);
                if (cp80SeedPolicy == "veto" &&
                    cp80Evidence.PersistentNegative(Risks[riskIndex] * scale))
                {
                    restoredDirectional = cp84DirectionalVeto &&
                        directionalEvidence.TryGetValue(directionalKey, out var bySide) &&
                        bySide.Count == 32 && bySide.Score(Risks[riskIndex] * scale) > 0;
                    if (!restoredDirectional)
                    {
                        Bump("Cp80SeedVeto:" + point.Symbol);
                        continue;
                    }
                    Bump($"Cp84DirectionalVetoLifted:{point.Symbol}:{point.Side}");
                }
                if (cp80SeedPolicy == "rank")
                {
                    int selected = cp80Evidence.Cp80SelectRisk(Risks, riskIndex, scale);
                    if (selected != riskIndex)
                        Bump("Cp80SeedRiskReduced:" + point.Symbol);
                    riskIndex = selected;
                }
            }
            if (unifiedArm == UnifiedArm.R8QualifiedRank && module.Id == 17 &&
                (observations < 16 || !(evidence[key].Score(Risks[riskIndex] * scale) > 0)))
            {
                Bump("R8PairedEvidenceRejected");
                continue;
            }

            if (!Cp17bRiskTape && !ArchivedGeometry && PersistenceExperiment && evidence.TryGetValue(key, out var persisted) &&
                persisted.PersistentNegative(Risks[riskIndex] * scale))
            {
                Bump("PersistentPairedNegativeRejected");
                continue;
            }
            double admissionScore = unifiedArm == UnifiedArm.ConfigurationMean && observations >= 16
                ? evidence[key].Score(Risks[riskIndex] * scale, penalizeUncertainty: false)
                : score;
            if (observations >= 16 && !FixedOrder && !(admissionScore > 0))
            {
                Bump("NonpositiveMaturedEvidence");
                continue;
            }

            var plan = geometry.Value;
            if (unifiedArm == UnifiedArm.RankFrictionAware && peak > 0 &&
                host.Account.Equity <= .75 * peak)
            {
                double exitCost = Fee(point.Symbol, plan.Entry, friction)
                    + Slip(point.Symbol, sym.Bid, friction);
                double stopDistance = Math.Abs(plan.Entry - plan.Stop);
                if (3 * (plan.EntryCost + exitCost) > stopDistance &&
                    (observations < 16 || !(evidence[key].Score(Risks[riskIndex] * scale) > 0)))
                {
                    Bump("DefensiveFrictionEvidenceRejected");
                    continue;
                }
            }
            var side = point.Side > 0 ? TradeType.Buy : TradeType.Sell;
            double marginPerUnit = sym.GetEstimatedMargin(side, sym.VolumeInUnitsMin) / sym.VolumeInUnitsMin;
            double risk = Risks[riskIndex] * scale;
            if (cp80Risk != null)
            {
                double factor = Cp80Scale(point.Symbol, host.Account.Equity, decision);
                risk *= factor;
                if (factor < 1)
                    Bump(point.Symbol == 1 ? "Cp80XauSeedReduced" : "Cp80EurSeedReduced");
            }
            double volume = sym.NormalizeVolumeInUnits((1 - c.EntrySizingBuffer) *
                Math.Min(sym.VolumeInUnitsMax, Math.Min(
                    reference * risk / (plan.PerRisk + risk * plan.EntryCost),
                    reference * .5 / (marginPerUnit + .5 * plan.EntryCost))), RoundingMode.Down);
            double minimum = sym.VolumeInUnitsMin;
            bool recovery = RecoveryEnabled && volume * .35 < minimum
                && minimum * (plan.PerRisk + Risks[riskIndex] * plan.EntryCost) <= reference * Risks[riskIndex]
                && FitsMinimumRecovery(host.Account.Equity, peak, owners.Count,
                    minimum * plan.EntryCost, minimum * plan.PerRisk);
            if (UnifiedRecoveryExperiment && peak > 0 && host.Account.Equity <= .70 * peak)
            {
                double minimumScore = observations >= 16
                    ? evidence[key].Score(minimum * plan.PerRisk / reference) : 0;
                if (unifiedArm == UnifiedArm.RankDefensiveEdge && !(minimumScore > 0))
                {
                    Bump("DefensivePairedEdgeRejected");
                    continue;
                }

                double modeledRisk = plan.PerRisk + Math.Max(0, sym.Ask - sym.Bid)
                    + Slip(point.Symbol, sym.Bid, friction);
                if (minimumScore > 0 && host.PendingOrders.Count == 0 &&
                    minimum * (plan.PerRisk + Risks[riskIndex] * plan.EntryCost) <= reference * Risks[riskIndex] &&
                    FitsMinimumRecovery(host.Account.Equity, peak, host.Positions.Count,
                        minimum * plan.EntryCost, minimum * modeledRisk) &&
                    UnifiedHeadroom.LimitUnits(host.Account.Equity, peak, 0, plan.EntryCost,
                        modeledRisk, sym.VolumeInUnitsStep, volume, adaptive: true) < minimum)
                    recovery = true;
            }

            if (recovery)
            {
                volume = minimum;
                Bump("MinimumRecoveryCandidates");
            }
            if (volume < minimum)
            {
                Bump("MinimumLotUnaffordable");
                continue;
            }

            if (SeedSizingExperiment)
            {
                score = EvidenceRankEnabled && observations >= 16
                    ? evidence[key].Score(volume * plan.PerRisk / reference) : 0;
                if (riskIndex != module.Risk)
                    Bump("Source15AdaptiveRiskIntent");
                if (riskIndex > module.Risk)
                    Bump("Source15HigherRiskIntent");
            }
            else if (IncumbentPreference && observations >= 16 &&
                lastFamily.GetValueOrDefault(point.Symbol) == module.Id)
                score += .0005;

            intents.Add(new(key, module.Sl, module.Tp, module.Hold, riskIndex, at, decision,
                plan, marginPerUnit * volume, 1.5 * plan.PerRisk * volume, volume, score, observations, recovery,
                StructuralEvidence: StructuralEvidenceEnabled && observations >= (StructuralMode ? 16 : 32) &&
                    evidence[key].Score(volume * plan.PerRisk / reference) > 0,
                RestoredDirectional: restoredDirectional));
        }

        if (intents.Count > 1)
        {
            Bump("CompetingEvents");
            if (RankOccupancyEnabled)
            {
                var prior = Rank(intents).First();
                for (int i = 0; i < intents.Count; i++)
                {
                    var item = intents[i];
                    if (item.GrowthScore > 0 && reference > 0)
                        intents[i] = item with { GrowthScore = item.GrowthScore /
                            (1 + Math.Max(0, (item.Geometry.Expires - decision).TotalHours) / 4
                               + item.EstimatedMargin / reference / .25) };
                }
                if (prior.Module != Rank(intents).First().Module)
                    Bump("OccupancyRankingChanged");
            }
            if (EvidenceRankEnabled && Rank(intents).First().Module !=
                Rank(intents.Select(i => i with { GrowthScore = 0 })).First().Module)
                Bump("PairedEvidencePriorityReversal");
        }
        foreach (var intent in Rank(intents))
        {
            int symbol = intent.Module.Symbol;
            if (owners.Count > 0 && (!ConcurrentPositions || owners.Values.Any(o => o.Module.Symbol == symbol)))
            {
                Bump("OwnershipConflict");
                if (intent.XauBasket)
                    XauAllocationAudit?.Invoke(at, "seed-ownership-conflict");
                continue;
            }
            if (BtcBasketPending?.Invoke() == true ||
                (XauBasketBusy?.Invoke() == true &&
                 (!ConcurrentPositions || symbol == 1 || XauBasketPending?.Invoke() == true)) ||
                (EurBasketBusy?.Invoke() == true && (symbol == 0 || EurBasketPending?.Invoke() == true)))
            {
                Bump("BasketOwnershipConflict");
                if (intent.XauBasket)
                    XauAllocationAudit?.Invoke(at, "basket-ownership-conflict");
                continue;
            }
            if (intent.XauBasket || intent.BtcBasket || intent.EurBasket)
            {
                bool eligible = !halted && host.Server.TimeInUtc < at.AddMinutes(1);
                bool committed = eligible && commitBasket!(intent);
                if (intent.XauBasket)
                    XauAllocationAudit?.Invoke(at,
                        committed ? "prepared" : !eligible ? "halted-or-expired" : "commit-refused");
                if (committed)
                    Bump(intent.XauBasket ? "XauBasketsPrepared" :
                        intent.BtcBasket ? "BtcBasketRequests" : "EurBasketsPrepared");
                continue;
            }
            if (decision < cooldown.GetValueOrDefault(symbol))
            {
                Bump("Cooldown");
                continue;
            }
            var counted = daily.GetValueOrDefault(symbol);
            int used = counted.Date == at.Date ? counted.Count : 0;
            bool quotaReached = used >= Days[c.Day];
            // CP91: extra attempts require matured, positive, paired-cost growth evidence.
            bool evidenceExpansion = cp91BasketAdmission == "evidence" && intent.MaturedSamples >= 32 &&
                double.IsFinite(intent.GrowthScore) && intent.GrowthScore > 0;
            if (quotaReached && cp83DailyQuota != "off" && !evidenceExpansion)
            {
                Bump("DailyContractLimit");
                continue;
            }
            if (halted)
                continue;
            if (cp86DefensiveEur && symbol == 0 && host.Account.Equity <= .70 * peak &&
                evidence.TryGetValue(intent.Module, out var eurEdge) &&
                eurEdge.BothNegativeMeans(Risks[intent.RiskIndex] * scale))
            {
                Bump($"Cp86DefensiveEurRejected:{decision.Year}");
                continue;
            }
            bool r8Limited = intent.Module.Family == 17 &&
                unifiedArm is UnifiedArm.R8CausalSweep or UnifiedArm.R8QualifiedRank;
            bool smc250Limited = Smc250Donor && intent.Module.Family == 18;
            if (r8Limited || smc250Limited)
            {
                string donor = smc250Limited ? "SMC250" : "R8";
                if (donorDailyDate != at.Date)
                    (donorDailyDate, donorDailyAttempts) = (at.Date, 0);
                if (donorDailyAttempts == 2)
                {
                    Bump(donor + "DailyContractLimit");
                    continue;
                }
                donorDailyAttempts++;
                Bump(donor + "Attempts");
            }
            if (cp83DailyQuota == null && cp91BasketAdmission == null)
                daily[symbol] = (at.Date, used + 1);
            bool filled = SubmitUnified(intent, scale);
            if (cp91BasketAdmission != null)
                Bump(filled ? "Cp91ConfirmedFill" : "Cp91UnfilledAttempt");
            if (cp91BasketAdmission != null && filled && quotaReached)
                Bump("Cp91EvidenceExpansionFill:" + symbol);
            if (cp91BasketAdmission != null && filled)
                daily[symbol] = (at.Date, used + 1);
            if (cp83DailyQuota != null && filled)
            {
                daily[symbol] = (at.Date, used + 1);
                if (quotaReached)
                    Bump($"Cp83FillBeyondDailyQuota:{symbol}");
            }
        }
    }

    internal static bool FitsMinimumRecovery(double equity, double highWater, int open, double cost, double risk)
    {
        if (open != 0 || !(highWater > 0) || !(equity > 0) || !(cost >= 0) || !(risk > 0))
            return false;
        double drawdown = 1 - equity / highWater;
        return drawdown >= .30 && drawdown < .45
            && cost + 1.5 * risk <= .20 * (equity - .55 * highWater);
    }

    internal static IOrderedEnumerable<UnifiedTradeIntent> Rank(IEnumerable<UnifiedTradeIntent> intents) =>
        intents.OrderByDescending(p => p.GrowthScore)
            .ThenByDescending(p => p.XauBasket).ThenByDescending(p => p.BtcBasket)
            .ThenByDescending(p => p.EurBasket)
            .ThenBy(p => p.Module.Symbol).ThenBy(p => p.Module.Family)
            .ThenBy(p => p.Geometry.Stop).ThenBy(p => p.Geometry.Target)
            .ThenBy(p => p.RiskIndex);

    bool SubmitUnified(UnifiedTradeIntent intent, double scale)
    {
        int symbol = intent.Module.Symbol;
        var g = intent.Geometry;
        var sym = host.Symbols.GetSymbol(Symbols[symbol]);
        double reference = Math.Min(host.Account.Balance, host.Account.Equity);
        double bid = sym.Bid;
        double distance = Math.Abs(g.Entry - g.Stop);
        double targetDistance = Math.Abs(g.Target - g.Entry);
        if (host.Server.TimeInUtc >= g.Expires || !sym.MarketHours.IsOpened(host.Server.TimeInUtc))
        {
            Bump("ExpiredAtSubmission");
            return false;
        }
        var side = g.Side > 0 ? TradeType.Buy : TradeType.Sell;
        string label = FormattableString.Invariant(
            $"RZSEED|{intent.SignalTime.Ticks}|{intent.Module.Family}:{intent.RiskIndex}|{++requests}");
        TradeResult result;
        host.UnifiedAbsoluteStop = g.Stop;
        host.UnifiedMinimumRecovery = intent.Recovery;
        if (StructuralEvidenceEnabled)
            host.V5Gate!.StructuralSeedEvidence = intent.StructuralEvidence;
        try
        {
            result = host.Send(side, sym.Name, intent.RequestedUnits, label,
                distance / sym.PipSize, targetDistance / sym.PipSize, "SOURCE15 unified replay");
        }
        finally
        {
            host.UnifiedAbsoluteStop = null;
            host.UnifiedMinimumRecovery = false;
            if (StructuralEvidenceEnabled)
                host.V5Gate!.StructuralSeedEvidence = false;
        }

        if (!result.IsSuccessful || result.Position == null)
        {
            cooldown[symbol] = host.Server.TimeInUtc.AddMinutes(5);
            Bump("NativeAdmissionRejected");
            return false;
        }

        var position = result.Position;
        if (intent.RestoredDirectional)
            directionalRestoredFills.Add(label);
        entries++;
        owners.Add(position.Id, intent);
        maximumPositions = Math.Max(maximumPositions, owners.Count);
        if (lastFamily.TryGetValue(symbol, out int previous) && previous != intent.Module.Family)
            switches++;
        lastFamily[symbol] = intent.Module.Family;
        Bump($"Fill:{symbol}:{intent.Module.Family}:{intent.RiskIndex}");
        if (intent.Recovery)
            Bump("MinimumRecoveryFills");
        if (position.VolumeInUnits < intent.RequestedUnits)
            Bump("ReducedNativeFill");

        if (!host.Protect(position, g.Stop, g.Target, ProtectionType.Absolute).IsSuccessful)
        {
            if (!host.ClosePosition(position).IsSuccessful)
                throw new InvalidOperationException("UNIFIED_UNPROTECTED_POSITION");
            Bump("ProtectionRejected");
        }
        else
        {
            host.Mark();
            double mark = g.Side > 0 ? sym.Bid : sym.Ask;
            double risk = position.VolumeInUnits * (Math.Max(0, g.Side * (position.EntryPrice - g.Stop))
                + Fee(symbol, position.EntryPrice, friction) + Fee(symbol, g.Stop, friction)
                + Slip(symbol, bid, friction));
            if (risk > reference * Risks[intent.RiskIndex] * (intent.Recovery ? 1 : scale) + 1e-8 ||
                host.Account.Margin > host.Account.Equity * .5 + 1e-8 ||
                g.Side * (g.Target - mark) <= 0 || g.Side * (mark - g.Stop) <= 0)
            {
                postfillCloses++;
                if (!host.ClosePosition(position).IsSuccessful)
                    throw new InvalidOperationException("UNIFIED_POSTFILL_CLOSE_FAILED");
            }
        }
        ManageUnified(host.Server.TimeInUtc);
        return true;
    }

    void ManageUnified(DateTime at)
    {
        if (XauBasketEnabled)
            maximumPositions = Math.Max(maximumPositions, host.Positions.Count);
        foreach (var position in host.Positions.ToArray())
        {
            if (!owners.TryGetValue(position.Id, out var owner))
            {
                if (IsCurrentXauBasketOrder?.Invoke(position.SymbolName, position.Label) == true ||
                    IsCurrentBtcBasketOrder?.Invoke(position.SymbolName, position.Label) == true ||
                    IsCurrentEurBasketOrder?.Invoke(position.SymbolName, position.Label) == true)
                    continue;
                throw new InvalidOperationException("UNIFIED_POSITION_WITHOUT_OWNER");
            }
            if (at >= owner.Geometry.Expires && !host.ClosePosition(position).IsSuccessful)
                throw new InvalidOperationException("UNIFIED_EXPIRY_CLOSE_FAILED");
        }
        while (cp56HistoryCursor < host.History.Count)
        {
            var historical = host.History[cp56HistoryCursor++];
            if (!owners.Remove(historical.PositionId, out var owner))
            {
                if (OwnsXauBasketOrder?.Invoke(historical.SymbolName, historical.Label) == true ||
                    OwnsBtcBasketOrder?.Invoke(historical.SymbolName, historical.Label) == true ||
                    OwnsEurBasketOrder?.Invoke(historical.SymbolName, historical.Label) == true)
                    continue;
                throw new InvalidOperationException("UNIFIED_SETTLEMENT_WITHOUT_OWNER");
            }
            record(historical);
            if (cp80Risk != null)
            {
                double risk = historical.VolumeInUnits * owner.Geometry.PerRisk;
                if (risk > 0 && double.IsFinite(historical.NetProfit))
                {
                    int symbol = owner.Module.Symbol;
                    if (!cp80Settled.TryGetValue(symbol, out var history))
                        cp80Settled.Add(symbol, history = new());
                    history.Enqueue((historical.ClosingTime, historical.NetProfit / risk));
                    if (history.Count > 16)
                        history.Dequeue();
                }
            }
            cooldown[owner.Module.Symbol] = historical.ClosingTime.AddMinutes(historical.NetProfit < 0 ? 60 : 5);
        }
        Observe();
        if (dd >= .6 || host.Account.Balance <= 0)
            halted = true;
    }

    readonly Dictionary<long, string> routedSwingBaskets = new();
    public void RecordRoutedSwingBasket(DateTime signal, string family)
    {
        if (RecoverV4Swing)
            routedSwingBaskets.Add(signal.Ticks, family);
    }

    public object? UnifiedAudit() => !UnifiedEnabled ? null : new
    {
        Arm = unifiedArm.ToString(), maximumPositions, switches,
        UnresolvedOwners = owners.Count, UnsettledShadows = shadows.Count,
        Counters = unifiedCounters,
        RoutedSwingBaskets = RecoverV4Swing ? routedSwingBaskets : null,
        Cp81RestoredXauSignals = cp81RestoredXauSignals.Count == 0 ? null : cp81RestoredXauSignals,
        Cp84DirectionalRestoredFills = cp84DirectionalVeto ? directionalRestoredFills : null
    };
}
