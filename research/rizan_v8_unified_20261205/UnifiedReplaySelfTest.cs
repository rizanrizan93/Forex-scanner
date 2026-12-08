static class UnifiedReplaySelfTest
{
    public static void Run()
    {
        var at = new DateTime(2012, 1, 2, 7, 0, 0, DateTimeKind.Utc);
        var geometry = new SeedGeometry(100, 99, 102, at.AddHours(1), 1, 0, 1);
        var lossSequence = Enumerable.Range(1, 8).Select(i => (at.AddDays(-i), -1d)).ToArray();
        Check(Math.Abs(SeedController.EarlyLossScale(lossSequence, 80, 100, at) - .5) < 1e-12 &&
              SeedController.EarlyLossScale(lossSequence, 95, 100, at) == 1,
            "CP80 loss budget only tightens before deep drawdown");
        Check(SeedController.EarlyLossScale(lossSequence.Take(7).Append((at, -50)), 80, 100, at) == 1 &&
              SeedController.EarlyLossScale(lossSequence, 80, 100, at.AddDays(31)) == 1,
            "CP80 attention excludes current or future settlements and expires stale evidence");

        var ranked = new[]
        {
            new UnifiedTradeIntent(new(1, 2), 0, 0, 0, 0, at, at, geometry, 1, 1, 1, .01, 16),
            new UnifiedTradeIntent(new(0, 3), 0, 0, 0, 0, at, at, geometry, 1, 1, 1, .01, 16),
            new UnifiedTradeIntent(new(1, 1), 0, 0, 0, 0, at, at, geometry, 1, 1, 1, .02, 16)
        };
        Check(SeedController.Rank(ranked).SequenceEqual(SeedController.Rank(ranked.Reverse())),
            "permutation invariant");
        Check(SeedController.Rank(ranked).Select(p => p.Module.Family).SequenceEqual(new[] { 1, 3, 2 }),
            "score and stable tie-break");

        var evidence = new PairedGrowthEvidence();
        for (int index = 0; index < 33; index++)
            evidence.Add(2, -1);
        Check(evidence.Count == 32 && evidence.Score(.02) < 0, "rolling paired-cost evidence");

        var resolved = new Row(at, 100, 103, 98, 100, .1, 0, true, true);
        var future = resolved with { At = at.AddMinutes(1), High = 1000, Low = 1 };
        foreach (var data in new[] { new Data { Rows = [resolved] }, new Data { Rows = [resolved, future] } })
        {
            var pair = new ShadowPair(data, 0, new ShadowLeg(geometry, 1, 1), new ShadowLeg(geometry, 1, 2));
            Check(!pair.Advance(at.AddMinutes(1), out _, out _), "strictly matured bar");
            Check(pair.Advance(at.AddMinutes(2), out double normal, out double stress), "settled pair");
            Check(Math.Abs(normal - -1.11) < 1e-10 && Math.Abs(stress - -1.22) < 1e-10,
                "physical prefix and future shock; simultaneous bracket hits resolve at the stop");
        }
        Check(SeedController.FitsMinimumRecovery(65, 100, 0, .1, .5), "minimum recovery below freeze");
        Check(!SeedController.FitsMinimumRecovery(55, 100, 0, .1, .5), "hard freeze");
        Check(!SeedController.FitsMinimumRecovery(65, 100, 1, .1, .5), "flat-wallet recovery only");
        Check(!SeedController.FitsMinimumRecovery(56, 100, 0, .1, .5), "stressed-headroom cap");
        var uncertain = new PairedGrowthEvidence();
        for (int i = 0; i < 16; i++)
            uncertain.Add(i == 0 ? 4 : -.2, i == 0 ? 4 : -.2);
        Check(uncertain.Score(.02, penalizeUncertainty: false) > 0 && uncertain.Score(.02) < 0,
            "positive paired mean below conservative ranking score");
        Check(UnifiedHeadroom.LimitUnits(60, 100, 1, .1, 1, .1, 20) == 1,
            "portfolio freeze headroom normalizes volume after open risk");
        Check(UnifiedHeadroom.LimitUnits(55, 100, 0, .1, 1, .1, 20) == 0,
            "headroom keeps the original high-water freeze");
        var nativeRank = SeedController.Rank(new[] {
            ranked[0] with { BtcBasket = true, GrowthScore = 0 },
            ranked[1] with { XauBasket = true, GrowthScore = 0 },
            ranked[2] with { GrowthScore = 0 }
        }).ToArray();
        Check(nativeRank[0].XauBasket && nativeRank[1].BtcBasket,
            "native basket priorities use the common rank");
        var xauContract = new UnifiedXauEdge.Key("test", 1, 0);
        var matured = Enumerable.Range(1, 64).Select(i => new UnifiedXauEdge.Evidence(
            xauContract, at.AddHours(i - 1), at.AddHours(i), 1, i <= 32 ? 1 : -3)).ToArray();
        var xauEdge = new UnifiedXauEdge(matured);
        var prefix = new UnifiedXauEdge(matured.Take(32));
        Check(!xauEdge.Allows(xauContract, at.AddHours(32), false), "XAU paired close is strictly matured");
        var after32 = at.AddHours(32).AddTicks(1);
        Check(xauEdge.Allows(xauContract, after32, false) && prefix.Allows(xauContract, after32, false),
            "XAU positive evidence matches the physical evidence prefix");
        Check(!xauEdge.Allows(xauContract with { Regime = 3 }, after32, false),
            "XAU regime evidence stays isolated");
        Check(!xauEdge.Allows(xauContract, at.AddHours(65), true), "XAU stress evidence reverses allocation");
        var xauQualification = new UnifiedXauEdge(matured, poolByFamily: true);
        var sparseRegime = xauContract with { Regime = 3 };
        Check(!xauQualification.Qualified(sparseRegime, at.AddHours(32), out _),
            "XAU qualification excludes evidence closed exactly at decision time");
        Check(xauQualification.Qualified(sparseRegime, after32, out bool pooled) && pooled,
            "XAU qualification can borrow mature evidence from the same family and side");
        Check(!xauQualification.Qualified(xauContract, at.AddHours(65), out pooled) && !pooled,
            "XAU qualification uses mature local evidence and reverses when paired edge turns negative");
        var lossesThenWins = Enumerable.Range(1, 64).Select(i => new UnifiedXauEdge.Evidence(
            xauContract, at.AddHours(i - 1), at.AddHours(i), i <= 32 ? -1 : 2, i <= 32 ? -1 : 2));
        var pairedLoss = new UnifiedXauEdge(lossesThenWins, poolByFamily: true);
        Check(!pairedLoss.HasMaturedPairedLoss(sparseRegime, at.AddHours(32)),
            "XAU loss veto excludes evidence available at the exact decision");
        Check(pairedLoss.HasMaturedPairedLoss(sparseRegime, after32) &&
              !pairedLoss.HasMaturedPairedLoss(sparseRegime with { Side = -1 }, after32),
            "XAU loss veto borrows only from the same family and side when local evidence is sparse");
        Check(!pairedLoss.HasMaturedPairedLoss(sparseRegime, at.AddHours(65)),
            "XAU loss veto reverses when the matured paired window improves");
        var supported = Enumerable.Range(1, 32).Select(i => new UnifiedXauEdge.Evidence(
            i <= 24 ? xauContract : sparseRegime, at.AddHours(i - 1), at.AddHours(i), 1, .8));
        var reroute = new UnifiedXauEdge(supported, poolByFamily: true);
        Check(!reroute.SupportsReroute(sparseRegime, at.AddHours(32), out _) &&
              reroute.SupportsReroute(sparseRegime, after32, out bool sharedReroute) && sharedReroute &&
              !reroute.SupportsReroute(sparseRegime with { Side = -1 }, after32, out _),
            "CP81 reroute requires completed local and same-direction pooled evidence");
        Check(!reroute.SupportsReroute(sparseRegime, after32.AddDays(91), out _),
            "CP81 reroute expires stale evidence");
        Check(UnifiedHeadroom.FitsQualifiedMinimum(62, 100, 2, .1, .5) &&
              !UnifiedHeadroom.FitsQualifiedMinimum(62, 100, 4.5, .1, .5) &&
              !UnifiedHeadroom.FitsQualifiedMinimum(55, 100, 0, .1, .5),
            "CP81 minimum consumes at most half the unreserved room and keeps the original floor");
        Check(UnifiedXauEdge.DirectionAligned(1, 3, 1, true) &&
              UnifiedXauEdge.DirectionAligned(-1, 3, -1, true) &&
              !UnifiedXauEdge.DirectionAligned(-1, 3, 1, true),
            "XAU volatile direction preserves both trends without allowing countertrend fallback");
        Check(!UnifiedXauEdge.DirectionAligned(1, 3, 1, false) &&
              !UnifiedXauEdge.DirectionAligned(1, 0, 1, true),
            "XAU volatile direction leaves disabled and range behavior unchanged");
        var priority = prefix.RankAtRisk(xauContract, .02);
        Check(priority.Count == 32 && priority.Score > 0 &&
            SeedController.Rank(new[] { ranked[0] with { GrowthScore = priority.Score },
                ranked[1] with { XauBasket = true, GrowthScore = 0 } }).First().Module == ranked[0].Module,
            "sufficient paired evidence overrides the static basket tie-break");
        Check(UnifiedHeadroom.LimitUnits(100, 100, 0, .1, .5, 1, 100, adaptive: true)
            == UnifiedHeadroom.LimitUnits(100, 100, 0, .1, .5, 1, 100),
            "adaptive headroom leaves zero-drawdown capacity unchanged");
        if (UnifiedHeadroom.RecoveryEnabled)
        {
            Check(UnifiedHeadroom.LimitUnits(60, 100, 0, .1, .1, 1, 100, adaptive: true) == 5 &&
                UnifiedHeadroom.LimitUnits(55, 100, 0, .1, .1, 1, 100, adaptive: true) == 3 &&
                UnifiedHeadroom.LimitUnits(48, 100, 0, .1, .1, 1, 100, adaptive: true) == 0,
                "CP114 controlled recovery preserves high-water reference and 48% equity floor");
            Check(UnifiedHeadroom.LimitUnits(55, 100, 5, .1, .1, 1, 100, adaptive: true) == 0,
                "CP114 open and reserved risk consume recovery budget");
            var recoveryPolicy = new StructuralRecovery();
            Check(recoveryPolicy.Freeze == .52 && recoveryPolicy.Halt == .57 && !recoveryPolicy.Active,
                "CP114 isolated soft freeze and halt; selector mode unchanged");
        }
        else
        {
        Check(UnifiedHeadroom.LimitUnits(60, 100, 0, .1, .1, 1, 100, adaptive: true) == 2 &&
            UnifiedHeadroom.LimitUnits(55, 100, 0, .1, .1, 1, 100, adaptive: true) == 0,
            "adaptive headroom spends 12 percent near freeze and preserves the same floor");
        }
        var choices = Enumerable.Range(0, 128)
            .Select(m => UnifiedIntraminutePath.LowFirst((ulong)m, 2026120601)).ToArray();
        Check(choices.Contains(false) && choices.Contains(true) &&
            !choices.SequenceEqual(Enumerable.Range(0, 128)
                .Select(m => UnifiedIntraminutePath.LowFirst((ulong)m, 2026120602))),
            "market minute ordering varies by minute and seed");
        var reserved = new Rizan.V5.AccountSnapshot(new DateTimeOffset(at), 520, 520, 10, 0, 20, 1,
            0, 0, true, true, true);
        var dd48 = new Rizan.V5.RiskState(1000, .48, false, reserved.At);
        bool RecoveryFits(double units, double freeze, double halt,
            Rizan.V5.AccountSnapshot a, Rizan.V5.RiskState state) =>
            StructuralRecovery.Fits(a, state, units, 1, .1, 5, 1, .04, .50, freeze, halt);
        Check(RecoveryFits(3, .50, .55, reserved, dd48), "structural budget activates at DD 48 with reserved risk and margin");
        Check(!RecoveryFits(3, .45, .50, reserved, dd48), "original governor still freezes at DD 45");
        Check(!RecoveryFits(4, .50, .55, reserved, dd48), "structural portfolio max cannot override symbol risk");
        Check(!RecoveryFits(3, .50, .55, reserved with { ReservedMargin = 80 }, dd48),
            "structural quote sizing charges reserved margin");
        Check(!RecoveryFits(3, .50, .55, reserved, dd48 with { Halted = true }),
            "structural allocator cannot override latched halt");
        Check(!RecoveryFits(3, .50, .55, reserved with { Equity = 474 }, dd48 with { Drawdown = .49 }),
            "structural safety floor survives projected adverse execution");
        var nearFreeze = reserved with { Balance = 551, Equity = 551, OpenRisk = 0, ReservedRisk = 0 };
        var dd45 = dd48 with { Drawdown = .449 };
        bool MinimumFits(Rizan.V5.AccountSnapshot account, Rizan.V5.RiskState state, double freeze) =>
            StructuralRecovery.FitsEvidenceMinimum(account, state, 1, .4, .1, 2, 0, .04, .50, freeze);
        Check(UnifiedHeadroom.LimitUnits(551, 1000, 0, .1, .4, 1, 1, adaptive: true) ==
            (UnifiedHeadroom.RecoveryEnabled ? 1 : 0) &&
            MinimumFits(nearFreeze, dd45, .45), "CP85 affordable minimum; CP114 optional floor");
        var inReserve = nearFreeze with { Equity = 545, Balance = 545 };
        Check(!MinimumFits(inReserve, dd45 with { Drawdown = .455 }, .45) &&
            MinimumFits(inReserve, dd45 with { Drawdown = .455 }, .48), "CP85 bounded recovery reserve");
        Check(!MinimumFits(nearFreeze with { ReservedRisk = .5 }, dd45, .45) &&
              !MinimumFits(nearFreeze with { ReservedPositions = 1 }, dd45, .45) &&
              !MinimumFits(nearFreeze with { Margin = 100 }, dd45, .45) &&
              !MinimumFits(nearFreeze, dd45 with { Halted = true }, .45), "CP85 portfolio and authority checks");
        Check(!MinimumFits(inReserve with { Equity = 520.5 }, dd45 with { Drawdown = .4795 }, .48),
            "CP85 projected equity cannot cross the recovery floor");
        var asc = Enumerable.Range(0, 810).Select(i =>
            new Row(at.Date.AddDays(i).AddMinutes(1), 100+i, 100+i, 100+i, 100+i, .2, 0, false, false)).ToArray();
        var d1 = new UnifiedXauD1Context(asc);
        var d1Prefix = new UnifiedXauD1Context(asc.Take(800));
        Check(!d1.Allowed(at.Date.AddDays(756).AddHours(12)), "D1 history warmup is required");
        Check(d1.Allowed(at.Date.AddDays(757)) && d1Prefix.Allowed(at.Date.AddDays(757)),
            "D1 breakout becomes available after the daily close in full and prefix fixtures");
        var d1Gap = new UnifiedXauD1Context(asc.Take(800).Append(asc[809]));
        Check(!d1Gap.Allowed(at.Date.AddDays(802)), "D1 admission expires on the next UTC date");
        // Federal Reserve H.15, 2014-09-15, closing two dates in the weekly release.
        // Nominal 2.54 -> 2.62 and real 0.42 -> 0.49, available after next NY midnight.
        var context = new UnifiedXauVintageContext(new[] {
            "decision_utc,dfii10_delta_bp,dgs10_delta_bp,dfii10_available_utc,dgs10_available_utc,yield_buy_allowed,yield_sell_allowed,known_news_window",
            "2014-09-16T04:00:00Z,,,,,False,False,",
            "2014-09-16T04:01:00Z,7,8,2014-09-16T04:00:00Z,2014-09-16T04:00:00Z,False,True,",
            "2014-09-16T04:02:00Z,7,8,2014-09-16T04:00:00Z,2014-09-16T04:00:00Z,False,True,False"
        });
        var exactRelease = new DateTime(2014,9,16,4,0,0,DateTimeKind.Utc);
        Check(!context.TryDirection(exactRelease,-1,false,out _), "No yield direction at the exact availability instant");
        Check(context.TryDirection(exactRelease.AddMinutes(1),-1,false,out var move) && move.BasisPoints==8,
            "Original sell-side yield rule uses available nominal yields");
        Check(!context.TryDirection(exactRelease.AddMinutes(1),1,false,out _) &&
            !context.TryDirection(exactRelease.AddMinutes(1),-1,true,out _), "Wrong direction and unknown calendar are denied");
        Check(context.TryDirection(exactRelease.AddMinutes(2),-1,true,out _), "Known no-news window is admitted");
        double[] cp80Risks = [.005, .01, .02, .04];
        var cp80Wins = new PairedGrowthEvidence();
        var cp80Loss = new PairedGrowthEvidence();
        var cp80Mixed = new PairedGrowthEvidence();
        for (int i = 0; i < 31; i++)
        {
            cp80Wins.Add(.8, .6);
            cp80Loss.Add(-.8, -1);
            cp80Mixed.Add(.8, -.2);
        }
        Check(cp80Loss.Cp80SelectRisk(cp80Risks, 3, 1) == 3 &&
            !cp80Loss.PersistentNegative(.04), "CP80 sparse fallback");
        Check(!cp80Loss.BothNegativeMeans(.04), "CP86 sparse evidence does not withhold headroom");
        cp80Wins.Add(.8, .6);
        cp80Loss.Add(-.8, -1);
        cp80Mixed.Add(.8, -.2);
        Check(cp80Wins.Cp80SelectRisk(cp80Risks, 3, 1) == 3, "CP80 preserve profitable risk");
        Check(cp80Loss.Cp80SelectRisk(cp80Risks, 3, 1) == 0, "CP80 reduce loss exposure");
        Check(cp80Loss.PersistentNegative(.04), "CP80 paired veto");
        Check(!cp80Mixed.PersistentNegative(.04), "CP80 mixed costs do not trigger veto");
        Check(cp80Loss.BothNegativeMeans(.04) && !cp80Mixed.BothNegativeMeans(.04) &&
            !cp80Wins.BothNegativeMeans(.04), "CP86 both matured cost means must be negative");
        Check(cp80Wins.Cp80SelectRisk(cp80Risks, 0, 1) == 0, "CP80 no upward risk");
        for (int i = 0; i < 32; i++)
            cp80Loss.Add(.8, .6);
        Check(!cp80Loss.PersistentNegative(.04) && cp80Loss.Cp80SelectRisk(cp80Risks, 3, 1) == 3,
            "CP80 reversible after new settled evidence");
        Console.WriteLine("CP80_SELFTEST_PASS cases=7");
        Console.WriteLine("UNIFIED_SELFTEST_PASS (legacy suite + CP80)");
    }

    static void Check(bool condition, string name)
    {
        if (!condition)
            throw new InvalidOperationException("UNIFIED_SELFTEST_FAILED " + name);
    }
}
