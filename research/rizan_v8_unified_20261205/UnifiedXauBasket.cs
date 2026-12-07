using cAlgo.API;
using Rizan.Portfolio;
using X = Rizan.Portfolio.Xau;

sealed partial class Simulation
{
    Leg? unifiedXauLeg;
    (DateTime Available, int Regime, int TrendDirection)[]? xauRegimes;
    UnifiedXauEdge? xauEdge;
    UnifiedXauD1Context? xauD1;
    UnifiedXauVintageContext? xauVintage;
    (DateTime Available, int Regime, int TrendDirection)[]? xauEurConfirmation;
    int xauEurCursor, lastEurRegime;
    int xauRegimeCursor;
    int currentXauRegime, currentXauTrendDirection;
    readonly string? xauChildScaling = Environment.GetEnvironmentVariable("RESEARCH_XAU_CHILD_SCALING");
    readonly string? xauProtectedAdd = Environment.GetEnvironmentVariable("RESEARCH_XAU_PROTECTED_ADD");
    readonly bool cp17bXauPairedLoss = Environment.GetEnvironmentVariable("RESEARCH_CP17B_XAU_PAIRED_LOSS") == "1";
    readonly bool auditCp78Xau = Environment.GetEnvironmentVariable("RESEARCH_CP78_XAU_TRACE") == "1";
    readonly bool preserveVolatileDirection = Environment.GetEnvironmentVariable("RESEARCH_CP79_XAU_DIRECTION") == "1";
    readonly string? cp81XauOpportunity = Environment.GetEnvironmentVariable("RESEARCH_CP81_XAU_OPPORTUNITY");
    readonly bool cp82VintageReroute = Environment.GetEnvironmentVariable("RESEARCH_CP82_VINTAGE_REROUTE") == "1";
    readonly Dictionary<long, XauDecisionTrace> cp78XauDecisions = new();
    readonly HashSet<long> unifiedXauBasketTimes = new();
    readonly HashSet<long> cp82RoutedSignals = new();
    UnifiedXauVintageContext? cp82Vintage;

    sealed record XauDecisionTrace(string Stage, double Equity, double UsedMargin,
        int OpenPositions, double RequestedUnits, double ApprovedUnits, string? Allocation = null);

    UnifiedTradeIntent? TraceXauRejection(DateTime at, string reason, double requested = 0, double approved = 0)
    {
        TraceXauDecision(at, reason, requested, approved);
        return null;
    }

    void TraceXauDecision(DateTime at, string stage, double requested, double approved)
    {
        if (auditCp78Xau)
            cp78XauDecisions.Add(at.Ticks, new(stage, host.Account.Equity,
                host.Account.Margin, host.Positions.Count, requested, approved));
    }

    public object? Cp78XauAudit() => !auditCp78Xau ? null : new
    {
        Signals = xt.Signals.ToDictionary(p => p.Key.Ticks, p =>
        {
            var signal = (X.Signal)p.Value.Signal;
            return new { signal.Side, signal.Origin };
        }),
        Decisions = cp78XauDecisions,
    };

    void ConfigureUnifiedBasket()
    {
        string? arm = Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED");
        string? cp80Budget = Environment.GetEnvironmentVariable("RESEARCH_CP80_LOSS_BUDGET");
        if (cp82VintageReroute &&
            (arm != "v9-cp17b-donor" || Environment.GetEnvironmentVariable("RESEARCH_CP80_SEED_POLICY") != "veto" ||
             cp81XauOpportunity != null || cp80Budget != null || auditCp78Xau || preserveVolatileDirection ||
             cp17bXauPairedLoss || Environment.GetEnvironmentVariable("RESEARCH_CP17B_NATIVE_BUDGET") != null))
            throw new InvalidOperationException("CP82_XAU_VINTAGE_REROUTE_SCOPE");
        if (cp81XauOpportunity != null &&
            (cp81XauOpportunity is not ("route" or "route-minimum") || arm != "v9-cp17b-donor" ||
             Environment.GetEnvironmentVariable("RESEARCH_CP80_SEED_POLICY") != "veto" ||
             cp80Budget != null || auditCp78Xau || preserveVolatileDirection || cp17bXauPairedLoss ||
             Environment.GetEnvironmentVariable("RESEARCH_CP17B_NATIVE_BUDGET") != null))
            throw new InvalidOperationException("CP81_XAU_OPPORTUNITY_SCOPE");
        if (cp80Budget != null &&
            (cp80Budget is not ("seed" or "shared") || arm != "v9-cp17b-donor" ||
             auditCp78Xau || preserveVolatileDirection || cp17bXauPairedLoss ||
             Environment.GetEnvironmentVariable("RESEARCH_CP17B_NATIVE_BUDGET") != null))
            throw new InvalidOperationException("CP80_RISK_BUDGET_SCOPE");
        if (auditCp78Xau && (arm != "v9-cp17b-donor" || cp17bXauPairedLoss))
            throw new InvalidOperationException("CP78_XAU_TRACE_SCOPE");
        if (preserveVolatileDirection && (arm != "v9-cp17b-donor" || cp17bXauPairedLoss || auditCp78Xau))
            throw new InvalidOperationException("CP79_XAU_DIRECTION_SCOPE");
        if (cp17bXauPairedLoss && arm != "v9-cp17b-donor")
            throw new InvalidOperationException("CP17B_XAU_PAIRED_LOSS_SCOPE");
        if (xauChildScaling != null && (xauChildScaling is not ("capacity" or "paired") ||
            arm != "v9-xau-displacement-full"))
            throw new InvalidOperationException("UNIFIED_XAU_CHILD_SCALING_SCOPE");
        if (xauProtectedAdd != null && (xauProtectedAdd is not ("protect" or "scale") ||
            arm != "v9-xau-displacement-full" || xauChildScaling != null))
            throw new InvalidOperationException("UNIFIED_XAU_PROTECTED_ADD_SCOPE");
        if (!seed.XauBasketEnabled)
            return;
        if (MacroDirection.Enabled || CP34BExecution.FullRecovered)
            throw new InvalidOperationException("UNIFIED_XAU_SCOPE");
        unifiedXauLeg = legs.Single(l => l.IsXau);
        if (xauProtectedAdd != null)
        {
            var robot = (X.RizanRobot)unifiedXauLeg.Context;
            robot.ResearchProtectedAddMode = xauProtectedAdd;
            robot.ResearchProtectedAddAudit = seed.RecordXauProtectedAdd;
        }
        seed.XauBasketBusy = () => unifiedXauLeg.Basket != null || unifiedXauLeg.Acks.Count != 0;
        seed.XauBasketPending = () => unifiedXauLeg.Acks.Count != 0 ||
            (unifiedXauLeg.Basket != null && (int)unifiedXauLeg.Basket.QueueStage >= 0) ||
            !string.IsNullOrEmpty((string)unifiedXauLeg.State.PendingLabel);
        seed.OwnsXauBasketOrder = OwnsXauBasketOrder;
        seed.IsCurrentXauBasketOrder = IsCurrentXauBasketOrder;
        if (auditCp78Xau)
            seed.XauAllocationAudit = (at, outcome) =>
                cp78XauDecisions[at.Ticks] = cp78XauDecisions[at.Ticks] with { Allocation = outcome };
        host.UnifiedSeedOwner = seed.OwnsSeedPosition;
        if (seed.Cp80SharedBudget)
            host.V5Gate!.Cp80NativeBudgetScale = seed.Cp80NativeScale;
        if (seed.BtcBasketEnabled)
            ConfigureUnifiedBtcBasket();
        if (seed.EurBasketEnabled)
            ConfigureUnifiedEurBasket();
        if (seed.XauRegimeEnabled)
            xauRegimes = AdaptiveGrowthBrain.UnifiedMarketHistory(xd);
        if (seed.IntermarketXauEnabled)
            xauEurConfirmation = AdaptiveGrowthBrain.UnifiedMarketHistory(ed);
        if (seed.XauVintageEnabled)
        {
            string context = Environment.GetEnvironmentVariable("RESEARCH_XAU_VINTAGE_CONTEXT")
                ?? throw new InvalidOperationException("Verified XAU vintage context is required");
            xauVintage = new(File.ReadLines(context));
        }
        if (cp82VintageReroute)
        {
            string context = Environment.GetEnvironmentVariable("RESEARCH_XAU_VINTAGE_CONTEXT")
                ?? throw new InvalidOperationException("CP82 requires verified XAU vintage context");
            cp82Vintage = new(File.ReadLines(context));
        }
        if (seed.D1RecoveryContext)
            xauD1 = new(xd.Rows);
        if (seed.XauEdgeEnabled)
            xauEdge = new(AdaptiveGrowthBrain.UnifiedXauEvidence(xd, xt, xauRegimes!),
                seed.PooledRegimeEnabled || seed.QualifiedXauIntake || cp17bXauPairedLoss ||
                cp81XauOpportunity != null || cp82VintageReroute);
    }

    void ManageProtectedXau(Leg leg, int currentIndex, DateTime completedAt, DateTime now)
    {
        if (xauProtectedAdd == null || completedAt.Minute % 5 != 0 || currentIndex < 5 ||
            (X.Basket?)leg.Basket is not X.Basket basket)
            return;
        for (int i=1; i<=5; i++)
            if (xd.Rows[currentIndex-i].At != completedAt.AddMinutes(-i))
                return;
        seed.RecordXauProtectedAdd("ClosedBarChecks",1);
        var robot = (X.RizanRobot)leg.Context;
        robot.ResearchProtectWinner(basket,completedAt,xd.Rows[currentIndex-1].Close,now);
    }

    bool OwnsXauBasketOrder(string symbol, string label)
    {
        var leg = unifiedXauLeg;
        if (leg == null || symbol != leg.Symbol ||
            !label.StartsWith(leg.Prefix + "|", StringComparison.Ordinal))
            return false;
        var fields = label.Split('|');
        return fields.Length >= 4 && long.TryParse(fields[1], out var ticks) &&
            unifiedXauBasketTimes.Contains(ticks);
    }

    bool IsCurrentXauBasketOrder(string symbol, string label)
    {
        var leg = unifiedXauLeg;
        if (leg == null || symbol != leg.Symbol)
            return false;
        var basket = (X.Basket?)(leg.Basket ?? leg.Tracked);
        if (basket == null)
            return false;
        long ticks = ((DateTime)basket.AtUtc).Ticks;
        return label.StartsWith(FormattableString.Invariant($"{leg.Prefix}|{ticks}|"), StringComparison.Ordinal);
    }

    UnifiedTradeIntent? ProposeUnifiedBasket(DateTime at, bool xauMarket)
    {
        var leg = unifiedXauLeg;
        if (seed.XauOffControl || leg == null || !xt.Signals.TryGetValue(at, out var point))
            return null;
        if (!xauMarket)
            return TraceXauRejection(at, "market-unavailable");
        if (leg.Basket != null || leg.Acks.Count != 0)
            return TraceXauRejection(at, "native-basket-busy");
        if ((bool)leg.State.Quarantined)
            return TraceXauRejection(at, "quarantined");
        if (host.Positions.Any(p => p.SymbolName == leg.Symbol))
            return TraceXauRejection(at, "xau-owned");

        var signal = (X.Signal)point.Signal;
        var decision = host.Server.TimeInUtc;
        if (signal.AtUtc > decision || decision >= at.AddMinutes(1) ||
            at <= (DateTime)leg.State.LastSignalUtc || at <= (DateTime)leg.State.LastRealExitUtc)
            return TraceXauRejection(at, "signal-clock-or-exit");

        if (xauD1 != null && signal.Origin == EntryFamilies.Incumbent)
        {
            bool d1Eligible = signal.Side > 0 && xauD1.Allowed(decision);
            seed.RecordD1GrowthAdmission(d1Eligible);
            if (!d1Eligible)
                return TraceXauRejection(at, "d1-filter");
        }

        bool vintageIncumbent = xauVintage != null && signal.Origin == EntryFamilies.Incumbent;
        if (vintageIncumbent)
        {
            bool admitted = xauVintage!.TryDirection(at, signal.Side, seed.XauVintageCalendar, out _);
            seed.RecordXauVintageAdmission(admitted);
            if (!admitted)
                return TraceXauRejection(at, "vintage-filter");
        }

        bool fromPool = false, supportsReroute = false;
        if (xauRegimes != null)
        {
            while (xauRegimeCursor < xauRegimes.Length && xauRegimes[xauRegimeCursor].Available <= decision)
            {
                var state = xauRegimes[xauRegimeCursor++];
                currentXauRegime = state.Regime;
                currentXauTrendDirection = state.TrendDirection;
            }
            bool followsTrend = UnifiedXauEdge.DirectionAligned(
                signal.Side, currentXauRegime, currentXauTrendDirection, preserveVolatileDirection);
            bool volatileFallback = followsTrend && currentXauRegime == 3;
            var key = new UnifiedXauEdge.Key(signal.Origin, signal.Side, currentXauRegime);
            if (cp17bXauPairedLoss)
            {
                bool blocked = xauEdge!.HasMaturedPairedLoss(key, decision);
                seed.RecordCp17bXauPairedLoss(blocked);
                if (blocked)
                    return TraceXauRejection(at, "paired-loss-veto");
            }
            bool allowed = seed.QualifiedXauIntake
                ? xauEdge!.Qualified(key, decision, out fromPool)
                : xauEdge?.Allows(key, decision, followsTrend, out fromPool,
                                  usePool: !cp17bXauPairedLoss && cp81XauOpportunity == null &&
                                           !cp82VintageReroute) ?? followsTrend;
            if (!allowed && cp82Vintage != null && signal.Origin == EntryFamilies.Incumbent)
            {
                bool restored = cp82Vintage.TryDirection(at, signal.Side, requireCalendar: false, out _) &&
                    !xauEdge!.HasMaturedPairedLoss(key, decision);
                if (restored)
                {
                    allowed = true;
                    cp82RoutedSignals.Add(at.Ticks);
                    seed.RecordCp81RestoredXauSignal(at);
                }
            }
            if (cp81XauOpportunity != null && (!allowed || cp81XauOpportunity == "route-minimum"))
            {
                supportsReroute = xauEdge!.SupportsReroute(key, decision, out bool rerouteFromPool);
                if (!allowed && supportsReroute)
                {
                    allowed = true;
                    fromPool = rerouteFromPool;
                    seed.RecordCp81RestoredXauSignal(at);
                }
            }
            if (volatileFallback)
                seed.RecordCp79VolatileTrend(allowed);
            if (fromPool && xauEurConfirmation != null)
            {
                while (xauEurCursor < xauEurConfirmation.Length &&
                    xauEurConfirmation[xauEurCursor].Available <= decision)
                    lastEurRegime = xauEurConfirmation[xauEurCursor++].Regime;
                if (lastEurRegime != signal.Side)
                {
                    seed.RecordXauIntermarketReject();
                    return TraceXauRejection(at, "intermarket-filter");
                }
            }
            if (allowed && fromPool)
                seed.RecordXauPooledAdmission();
            if (allowed != followsTrend)
                seed.RecordXauEvidenceOverride(allowed);
            bool preserved = seed.PreserveV4SwingRouter && ResearchXau.IsRoutedSwing(signal.Origin);
            if (vintageIncumbent && seed.XauVintageConfirmation)
                seed.RecordXauVintagePriceVote(allowed);
            bool replacesPriceVote = vintageIncumbent && !seed.XauVintageConfirmation;
            if (!allowed && !preserved && !replacesPriceVote && !seed.Cp17bNativeIntake && !seed.Cp88GrowthOnly)
            {
                seed.RecordXauRegimeReject();
                return TraceXauRejection(at, "market-regime-filter");
            }
        }

        var robot = (X.RizanRobot)leg.Context;
        var basket = robot.PreviewUnifiedBasket(signal, decision);
        if (basket == null && xauChildScaling == null || basket != null && basket.ExitUtc <= decision)
            return TraceXauRejection(at, basket == null ? "native-preview-refused" : "native-preview-expired");

        var symbol = host.Symbols.GetSymbol(leg.Symbol);
        double unit = robot.UnifiedChildUnits;
        var gate = host.V5Gate!;
        if (supportsReroute && cp81XauOpportunity == "route-minimum")
            gate.Cp81XauMinimumUntil = at.AddMinutes(1);
        var contract = new UnifiedXauEdge.Key(signal.Origin, signal.Side, currentXauRegime);
        double capital = Math.Min(host.Account.Balance, host.Account.Equity);
        double ChildRisk(X.Basket plan) => plan.InitialRiskAllocation / plan.InitialWanted;
        double Capacity(X.Basket plan) => gate.Preflight(decision, host.Account, host.Positions, host.Symbols,
            host.PendingOrders.Count, leg.Symbol, plan.InitialWanted * unit, unit, ChildRisk(plan) / unit, cfg.Cost);
        if (basket != null && (seed.NativeXauRecoveryEnabled || seed.StructuralEvidenceEnabled) && xauEdge != null)
        {
            var (edge, matured) = xauEdge.RankAtRisk(
                contract, ChildRisk(basket) / capital);
            if (matured >= (seed.StructuralMode || seed.NativeXauRecoveryEnabled ? 16 : 32) && edge > 0)
            {
                if (seed.NativeXauRecoveryEnabled)
                    gate.QualifiedXauRecoveryUntil = at.AddMinutes(1);
                if (seed.StructuralEvidenceEnabled)
                    gate.StructuralXauEvidenceUntil = at.AddMinutes(1);
            }
        }

        double cap = basket == null ? 0 : Capacity(basket);
        bool expanded = false;
        if (xauChildScaling != null && robot.PreviewUnifiedBasket(signal, decision, expandChildren: true) is X.Basket alternative &&
            alternative.InitialWanted > (basket?.InitialWanted ?? 0) && alternative.ExitUtc > decision)
        {
            seed.RecordXauExpandedChildren("Considered");
            double extraCapacity = Capacity(alternative);
            if (extraCapacity <= cap)
                seed.RecordXauExpandedChildren("BudgetLimited");
            else
            {
                double risk = ChildRisk(alternative) / (unit * capital);
                var (adaptiveScore, sample) = xauEdge!.RankAtRisk(contract, extraCapacity * risk);
                double ordinaryScore = cap > 0 ? xauEdge.RankAtRisk(contract, cap * risk).Score : 0;
                if (xauChildScaling == "capacity" || sample == 32 && adaptiveScore > Math.Max(0, ordinaryScore))
                {
                    basket = alternative;
                    cap = extraCapacity;
                    expanded = true;
                    seed.RecordXauExpandedChildren("Selected");
                }
                else
                    seed.RecordXauExpandedChildren("EvidenceLimited");
            }
        }
        if (basket == null || cap < symbol.VolumeInUnitsMin)
            return TraceXauRejection(at, "below-volume-minimum", (basket?.InitialWanted ?? 0) * unit, cap);

        double oneChildRisk = ChildRisk(basket);
        var geometry = new SeedGeometry(basket.Entry, basket.Stop, basket.Target, basket.ExitUtc,
            oneChildRisk, Math.Abs(symbol.Ask - symbol.Bid), signal.Side);
        double rankRisk = (cap / unit) * oneChildRisk / capital;
        var (score, count) = seed.EvidenceRankEnabled && xauEdge != null
            ? fromPool ? xauEdge.RankPooledAtRisk(contract, rankRisk) : xauEdge.RankAtRisk(contract, rankRisk)
            : (0d, 0);
        TraceXauDecision(at, "proposed", basket.InitialWanted * unit, cap);
        return new(new(1, 0), 0, 0, 0, 0, at, decision, geometry,
            symbol.GetEstimatedMargin(signal.Side > 0 ? TradeType.Buy : TradeType.Sell, cap),
            (cap / unit) * oneChildRisk * 1.5, cap, score, count, XauBasket: true, ExpandedXauChildren: expanded);
    }

    bool CommitUnifiedBasket(UnifiedTradeIntent intent)
    {
        var leg = unifiedXauLeg!;
        if (leg.Basket != null || leg.Acks.Count != 0 ||
            host.Positions.Any(p => p.SymbolName == leg.Symbol))
            return false;
        if (!xt.Signals.TryGetValue(intent.SignalTime, out var point))
            return false;
        var signal = (X.Signal)point.Signal;
        DateTime at = intent.SignalTime;
        UnifiedXauVintageContext.YieldMove move = new(-signal.Side, at);
        bool reroutedVintage = cp82RoutedSignals.Contains(at.Ticks);
        var activeVintage = reroutedVintage ? cp82Vintage : xauVintage;
        bool actualVintage = activeVintage != null && !seed.XauVintageConfirmation && signal.Origin == EntryFamilies.Incumbent;
        if (actualVintage && !activeVintage!.TryDirection(at, signal.Side, seed.XauVintageCalendar, out move))
            return false;
        double delta = actualVintage ? move.BasisPoints / 100d : move.BasisPoints;
        leg.Set("_snapshot", new X.ExternalSnapshot
        {
            ProducedUtc = at, CoverageFromUtc = at.AddMinutes(-30), CoverageToUtc = at.AddMinutes(495),
            ForexFactoryOk = true, BlsOk = true, Dgs10 = !actualVintage || signal.Side < 0 ? new() { Delta = delta, AvailableUtc = move.AvailableUtc } : null,
            Dfii10 = !actualVintage || signal.Side > 0 ? new() { Delta = delta, AvailableUtc = move.AvailableUtc } : null
        });
        leg.EntryBalance = host.Account.Balance;
        if (intent.ExpandedXauChildren)
            ((X.RizanRobot)leg.Context).PrepareUnifiedExpandedBasket(signal, host.Server.TimeInUtc);
        else
            leg.Call("PrepareBasket", signal, host.Server.TimeInUtc);
        if (leg.Basket == null)
            return false;
        if (intent.ExpandedXauChildren)
            seed.RecordXauExpandedChildren("Prepared");
        leg.Tracked = leg.Basket;
        unifiedXauBasketTimes.Add(at.Ticks);
        if (ResearchXau.AuditedOrigin(signal.Origin))
            seed.RecordRoutedSwingBasket(at, signal.Origin);
        return true;
    }
}
