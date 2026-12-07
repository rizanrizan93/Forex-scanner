"""Apply the research overlay to the exact CP56 native tree."""
import argparse
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent


def rewrite(path, replacements):
    source = path.read_text()
    for old, new in replacements:
        if source.count(old) != 1:
            raise ValueError(f"{path.name}: expected one anchor: {old[:110]}")
        source = source.replace(old, new)
    path.write_text(source)


def apply(tree):
    native = tree / "native_replay"
    rewrite(native / "SeedController.cs", [
        ("sealed class SeedController {", "sealed partial class SeedController {"),
        (" public void Manage(DateTime at){if(c==null||graduated!=null)return;",
         " public void Manage(DateTime at){if(UnifiedEnabled){ManageUnified(at);return;}if(c==null||graduated!=null)return;"),
    ])
    rewrite(native / "Replay.cs", [
        ("sealed class Simulation", "sealed partial class Simulation"),
        (" public Row[] Rows=Array.Empty<Row>();", """ public Row[] Rows=Array.Empty<Row>();
 public static readonly double QuoteSpreadScale =
  Environment.GetEnvironmentVariable("RESEARCH_V8_SPREAD_X2")=="1"?2d:1d;"""),
        ('xau?double.Parse(p[5],CultureInfo.InvariantCulture):.00001',
         '(xau?double.Parse(p[5],CultureInfo.InvariantCulture):.00001)*QuoteSpreadScale'),
        ('bs=bb*.0005;', 'bs=bb*(.0005*Data.QuoteSpreadScale);'),
        ('sym.Ask=sym.Bid*1.0005;', 'sym.Ask=sym.Bid*(1+.0005*Data.QuoteSpreadScale);'),
        (" double Path(Row r,int sec,int side){ulong key=unchecked((ulong)r.At.Ticks/600000000UL);",
         """ readonly ulong? unifiedIntraminuteSeed =
     ulong.TryParse(Environment.GetEnvironmentVariable("RESEARCH_V8_INTRAMINUTE_SEED"),out var pathSeed)
         ? pathSeed : null;
 double Path(Row r,int sec,int side){ulong minute=unchecked((ulong)r.At.Ticks/600000000UL);ulong key=minute;"""),
        ("bool lowFirst=((key^(cfg.Adverse?0UL:1UL))&1)==0;", """bool lowFirst=unifiedIntraminuteSeed is ulong seed
    ? UnifiedIntraminutePath.LowFirst(minute,seed) : ((key^(cfg.Adverse?0UL:1UL))&1)==0;"""),
        ('if(args.Length==1&&args[0]=="--filter-selftest")',
         'if(args.Length==1&&args[0]=="--unified-selftest"){UnifiedReplaySelfTest.Run();return;}\n'
         'if(args.Length==1&&args[0]=="--filter-selftest")'),
        (" public object Run(){\n  bool cp37Waiting", " public object Run(){\n  seed.ValidateUnifiedScope();\n  ConfigureUnifiedBasket();\n  bool cp37Waiting"),
        ("seed.Manage(host.Server.TimeInUtc);seed.Enter(at);if(seed.GrowthEnabled)",
         "seed.Manage(host.Server.TimeInUtc);if(seed.UnifiedEnabled)seed.EnterUnified(at,he,hx,ed,xd,"
         "ProposeUnifiedBasket(at,hx),ProposeUnifiedBtcBasket(at,hb),ProposeUnifiedEurBasket(at,he),CommitUnifiedNativeBasket);"
         "else seed.Enter(at);if(seed.GrowthEnabled)"),
        ('if(V5ReplayGate.Enabled)File.WriteAllText(args[2]+".v5_gate.json",JsonSerializer.Serialize(engine.V5Audit()));',
         'if(V5ReplayGate.Enabled)File.WriteAllText(args[2]+".v5_gate.json",JsonSerializer.Serialize(engine.V5Audit()));'
         'if(engine.UnifiedAudit() is object unifiedAudit)File.WriteAllText(args[2]+".unified.json",JsonSerializer.Serialize(unifiedAudit));'
         'if(engine.Cp78XauAudit() is object cp78)File.WriteAllText(args[2]+".cp78_xau.json",JsonSerializer.Serialize(cp78));'),
        ("if(l.IsXau&&l.Basket!=null&&(!AdaptiveGrowthBrain.Enabled",
         "if(!seed.XauBasketEnabled&&l.IsXau&&l.Basket!=null&&(!AdaptiveGrowthBrain.Enabled"),
        ("    if(l.IsXau&&l.Basket!=null&&ix>0){dynamic b=l.Basket!;",
         "    if(l.IsXau)ManageProtectedXau(l,ix,at,phaseTime);\n"
         "    if(l.IsXau&&l.Basket!=null&&ix>0){dynamic b=l.Basket!;"),
        (" public object? V5Audit()=>host.V5Gate?.Audit();",
         " public object? V5Audit()=>host.V5Gate?.Audit();\n public object? UnifiedAudit()=>seed.UnifiedAudit();"),
    ])
    rewrite(native / "ResearchXau.cs", [
        (" public static Tape Generate(Data data){", """ internal static bool CalendarFree =>
  Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED")
   is "v9-v4-swing-calendar-free" or "v9-v4-swing-original-router" or "v9-r12-growth"
      or "v9-xau-swing-hold" or "v9-xau-displacement-full" or "v9-xau-d1-756-regime" or "v9-xau-vintage-yield" or "v9-xau-vintage-yield-news";
 internal static bool DisplacementFull=>Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED")=="v9-xau-displacement-full";
 internal static bool SwingHold=>Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED")=="v9-xau-swing-hold";
 internal static bool HoldsOvernight(string origin)=>SwingHold&&IsRoutedSwing(origin);
 internal static bool AuditedOrigin(string origin)=>IsRoutedSwing(origin)||(DisplacementFull&&origin==EntryFamilies.XauDisplacement);
 internal static bool IsRoutedSwing(string origin) =>
  origin is EntryFamilies.XauH2Compress32 or EntryFamilies.XauH4Sweep16 or EntryFamilies.XauH4Trend24;
 public static Tape Generate(Data data){"""),
        ("  bool h2=Environment.GetEnvironmentVariable", """  if(DisplacementFull)
   Console.WriteLine("XAU_H1_DISPLACEMENT_ALL="+sig.Count+" PRE2019="+sig.Count(x=>x.Key.Year<2019));
  bool h2=Environment.GetEnvironmentVariable"""),
        ("r.At>=new DateTime(2018,1,1,0,0,0,DateTimeKind.Utc)",
         "CalendarFree||r.At>=new DateTime(2018,1,1,0,0,0,DateTimeKind.Utc)"),
        ("if(i<look||at.Year<2019||b.Count!=tf",
         "if(i<look||(!CalendarFree&&at.Year<2019)||b.Count!=tf"),
        ("||b.Count<180||at.Year<2019||at.DayOfWeek",
         "||b.Count<180||(!CalendarFree&&at.Year<2019)||at.DayOfWeek"),
    ])
    rewrite(tree / "source/EntryFamilies.cs", [
        ("||at.Year<2019||at.Hour<5", """||
#if REPLAY
           (!global::ResearchXau.DisplacementFull&&at.Year<2019)
#else
           at.Year<2019
#endif
           ||at.Hour<5"""),
    ])
    rewrite(tree / "source/xau/FrozenCore.cs", [
        ("public sealed class Basket\n{", """public sealed class Basket
{
#if REPLAY
    internal bool ResearchExpandedChildren { get; set; }
    internal double ResearchProtectedStageBudget { get; set; }
#endif"""),
        ("if(exit>daily)exit=daily;", """if(exit>daily
#if REPLAY
           &&!global::ResearchXau.HoldsOvernight(signal.Origin)
#endif
        )exit=daily;"""),
        ("public static double StageAllocation(FrozenContract c,Basket b,int stage) => stage==0 ? b.InitialRiskAllocation :\n        b.RemainingStageBudget*Math.Pow(stage+1,c.WeightPower)/Enumerable.Range(1,c.Stages-1).Sum(k=>Math.Pow(k+1,c.WeightPower));",
         """public static double StageAllocation(FrozenContract c,Basket b,int stage)
    {
        if (stage==0) return b.InitialRiskAllocation;
        double usual = b.RemainingStageBudget*Math.Pow(stage+1,c.WeightPower)/Enumerable.Range(1,c.Stages-1).Sum(k=>Math.Pow(k+1,c.WeightPower));
#if REPLAY
        if (stage==1 && b.ResearchProtectedStageBudget>0) return Math.Min(usual,b.ResearchProtectedStageBudget);
#endif
        return usual;
    }"""),
    ])
    rewrite(tree / "source/xau/XauSendReference.cs", [
        ("  var b=FrozenCore.StartBasket(contract", """#if REPLAY
  if(template.ResearchExpandedChildren)contract=contract with{BalanceStepUsd=contract.BalanceStepUsd*.5};
#endif
  var b=FrozenCore.StartBasket(contract"""),
        ("  b.Sequence=template.Sequence;return b;", """#if REPLAY
  b.ResearchExpandedChildren=template.ResearchExpandedChildren;
#endif
  b.Sequence=template.Sequence;return b;"""),
    ])
    rewrite(native / "ApiStubs.cs", [
        (" protected TradeResult ExecuteMarketOrder(TradeType side,string symbol,double volume,string label,double sl,double tp,string comment){",
         " internal double? UnifiedAbsoluteStop { get; set; }\n"
         " internal bool UnifiedMinimumRecovery { get; set; }\n"
         " protected TradeResult ExecuteMarketOrder(TradeType side,string symbol,double volume,string label,double sl,double tp,string comment){"),
        ("   v5SeedStop=(d>0?before.Ask:before.Bid)",
         "   v5SeedStop=UnifiedAbsoluteStop??((d>0?before.Ask:before.Bid)"),
        ("*before.PipSize;\n  }", "*before.PipSize);\n  }"),
        ("label,v5SeedStop,out var approvedVolume)", "label,v5SeedStop,out var approvedVolume,UnifiedMinimumRecovery)"),
    ])
    rewrite(native / "V5ReplayGate.cs", [
        (" readonly OrderAuthority authority;", """ readonly OrderAuthority authority;
 readonly StructuralRecovery structural = new();
 internal bool StructuralSeedEvidence { get; set; }
 internal DateTime StructuralXauEvidenceUntil { get; set; }
 long structuralChecks, structuralApproved, structuralAboveLegacyFreeze;
 readonly Dictionary<string,long> structuralApprovalsBySymbol=new();
 sealed record Cp85Fill(string Label,DateTime EntryTime,string Symbol,double Volume,double Drawdown);
 readonly Dictionary<string,double> cp85RecoveryPending=new();
 readonly List<Cp85Fill> cp85RecoveryFills=new();
 bool HasStructuralEvidence(string symbol,DateTime at,bool seed)=>seed?StructuralSeedEvidence:
     symbol=="XAUUSD"&&at<StructuralXauEvidenceUntil;
 bool FitsCp85Minimum(AccountSnapshot account,IReadOnlyList<Position> positions,SymbolsCollection symbols,
     string symbol,bool seed,double units,double risk,double cost,double margin,double symbolCap,double marginCap,double feeFactor)=>
   structural.EvidenceMinimum&&HasStructuralEvidence(symbol,account.At.UtcDateTime,seed)&&
   StructuralRecovery.FitsEvidenceMinimum(account,authority.RiskState,units,risk,cost,margin,
     positions.Where(p=>p.SymbolName==symbol).Sum(p=>PositionRisk(p,symbols,feeFactor)),
     symbolCap,marginCap,structural.Freeze,structural.MinimumRecoveryStart);
 internal DateTime QualifiedXauRecoveryUntil { get; set; }
 internal DateTime Cp81XauMinimumUntil { get; set; }
 long cp81MinimumSizingCalls, cp81MinimumAdmissions;
 internal Func<string,double,DateTime,double>? Cp80NativeBudgetScale { get; set; }
 long cp80NativeBudgetReductions;
 long unifiedXauRecoverySizes, unifiedXauRecoveryAdmitted, unifiedJointBudgetAttempts;
 readonly string? cp17bNativeBudget =
     Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED")=="v9-cp17b-donor" ?
     Environment.GetEnvironmentVariable("RESEARCH_CP17B_NATIVE_BUDGET") : null;
 bool UseCp17bNativeHeadroom(string symbol) =>
     cp17bNativeBudget is "headroom" or "full" && symbol is "XAUUSD" or "BTCUSD";
 long cp17bNativeBudgetCalls;
 readonly bool unifiedXauDownside =
     Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED") is "rank-xau-downside-guard" or "rank-xau-intermarket" or "rank-friction-aware" or "v9-cp17b-donor" or "v9-cp17b-native" or "v9-10512-causal" or "v9-xau-off-control" or "v9-xau-qualified" or "v9-v4-swing-calendar-free" or "v9-v4-swing-original-router" or "v9-smc250" or "v9-r12-growth" or "v9-xau-swing-hold" or "v9-xau-displacement-full" or "v9-xau-d1-756-regime" or "v9-xau-vintage-yield" or "v9-xau-vintage-yield-news";
 long unifiedXauDownsideChecks, unifiedXauDownsideReductions;
 readonly bool unifiedJointBudget =
     Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED") is "rank-joint-budget" or "rank-occupancy";
 bool unifiedHeadroom => structural.Active || adaptiveUnifiedHeadroom || Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED")
     is "fixed-headroom" or "three-asset-headroom" or "three-asset-regime" or "three-asset-sizing" or "three-asset-compound" or "three-asset-eur" or "three-asset-persistence" or "growth-static08" or "growth-fast10" or "btc-recovered-low" or "xau-matured-edge" or "cross-module-rank";
 bool adaptiveUnifiedHeadroom => structural.Active ||
     Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED") is "drawdown-headroom" or "rank-with-headroom" or "r8-causal-sweep" or "r8-qualified-rank" or "rank-minlot-recovery" or "rank-defensive-edge" or "rank-xau-native-recovery" or "rank-joint-budget" or "rank-occupancy" or "rank-cp51-compound" or "rank-occupancy-only" or "rank-pooled-regime" or "rank-xau-downside-guard" or "rank-v4-contract" or "rank-v4-contract-risk" or "rank-xau-intermarket" or "rank-friction-aware" or "v9-cp17b-donor" or "v9-cp17b-native" or "v9-10512-causal" or "v9-xau-off-control" or "v9-xau-qualified" or "v9-v4-swing-calendar-free" or "v9-v4-swing-original-router" or "v9-smc250" or "v9-r12-growth" or "v9-xau-swing-hold" or "v9-xau-displacement-full" or "v9-xau-d1-756-regime" or "v9-xau-vintage-yield" or "v9-xau-vintage-yield-news";"""),
        (" readonly string cp33DynamicFactor;", """ readonly string cp33DynamicFactor;
 readonly string? unifiedRecipe=Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED") switch{
   "growth-static08"=>"STATIC08",
   "growth-fast10"=>"STATIC08_FAST10",
   _=>null
 };
 double GrowthMargin(double equity)=>unifiedRecipe!=null?.40:CP52Margin&&equity>=1000?.44:.50;"""),
        ("  adaptiveCapCalls++;", """  if(unifiedRecipe!=null)
   cap=CP33DynamicSymbol.Cap(unifiedRecipe,authority.RiskState,equity);
  if(structural.Mode==StructuralRecoveryMode.Fast)
   cap=authority.RiskState.Drawdown<.30?CP39Policy.Cap("STATIC08_FAST10",authority.RiskState.Drawdown):Math.Min(.04,cap);
  if((unifiedXauDownside||structural.Active)&&symbol=="XAUUSD"&&cp17bNativeBudget!="full"){
   unifiedXauDownsideChecks++;
   double latestDd=authority.RiskState.Peak>0?1-equity/authority.RiskState.Peak:0;
   if(Math.Max(authority.RiskState.Drawdown,latestDd)>=.15&&hyper?.HasPersistentLoss(symbol,at)==true){
    cap=Math.Min(cap,.02);
    unifiedXauDownsideReductions++;
   }
  }
  if(Cp80NativeBudgetScale is { } lossScale){
   double factor=lossScale(symbol,equity,at);
   cap*=factor;
   if(factor<1)cp80NativeBudgetReductions++;
  }
  adaptiveCapCalls++;"""),
        ('cp33DynamicFactor=="CONTROL"&&!CP52Cap?growthConfig:','cp33DynamicFactor=="CONTROL"&&!CP52Cap&&unifiedRecipe==null&&!unifiedXauDownside&&!structural.Active&&Cp80NativeBudgetScale==null?growthConfig:'),
        ('  if(CP52Margin&&v.Account.Equity>=1000)effective=effective with{MarginCap=Math.Min(effective.MarginCap,.44)};',
         '  effective=effective with{MarginCap=Math.Min(effective.MarginCap,GrowthMargin(v.Account.Equity))};'),
        ('if(growth&&(CP33EExposure.IsNew(cp33DynamicFactor)||(CP52Cap&&a.Equity>=1000)))',
         'if(growth&&(unifiedRecipe!=null||(unifiedXauDownside||structural.Active)&&symbol=="XAUUSD"||CP33EExposure.IsNew(cp33DynamicFactor)||(CP52Cap&&a.Equity>=1000)))'),
        ('postCapital*(growth&&CP52Margin&&a.Equity>=1000?.44:.5)',
         'postCapital*(growth?GrowthMargin(a.Equity):.5)'),
        ('denied,cp33DynamicFactor,adaptiveCapCalls','denied,cp33DynamicFactor,unifiedRecipe,unifiedXauRecoverySizes,unifiedXauRecoveryAdmitted,unifiedJointBudgetAttempts,unifiedXauDownsideChecks,unifiedXauDownsideReductions,cp17bNativeBudget,cp17bNativeBudgetCalls,cp80NativeBudgetReductions,cp81MinimumSizingCalls,cp81MinimumAdmissions,structuralMode=structural.Mode.ToString(),structuralFreeze=structural.Freeze,structuralHalt=structural.Halt,structuralChecks,structuralApproved,structuralAboveLegacyFreeze,structuralApprovalsBySymbol,cp85RecoveryFills,cp85Pending=cp85RecoveryPending.Count,adaptiveCapCalls'),
        ("authority=new(new RiskConfig(SingleBasketLimit:", "authority=new(new RiskConfig(SoftDD:structural.GrowthOnly?.98:.20,DefensiveDD:structural.GrowthOnly?.985:.30,FreezeDD:structural.Freeze,HaltDD:structural.Halt,SingleBasketLimit:"),
        ("positions.Count(p=>p.SymbolName==symbol)),cp34aHeadroom);",
         "positions.Count(p=>p.SymbolName==symbol)),cp34aHeadroom,freeze);"),
        ("  return GrowthEnvelope.Size(effective,v.Account,authority.RiskState,new GrowthCapacityInput",
         """  bool singleBudget=structural.Applies(authority.RiskState,HasStructuralEvidence(symbol,v.Account.At.UtcDateTime,false));
  if(singleBudget)
    return structural.Limit(v.Account,authority.RiskState,Math.Min(desired,s.VolumeInUnitsMax),
       s.VolumeInUnitsMin,step,riskUnit,costUnit,s.Ask/s.Leverage,
       positions.Where(p=>p.SymbolName==symbol).Sum(p=>PositionRisk(p,symbols,feeFactor)),
       effectiveCap,effective.MarginCap);
  bool cp17bBudget=UseCp17bNativeHeadroom(symbol);
  if(cp17bBudget)cp17bNativeBudgetCalls++;
  double freeze=structural.EvidenceMinimum?.45:structural.Freeze;
  if(!structural.GrowthOnly&&unifiedHeadroom&&!cp17bBudget){
    double requested=desired;
    desired=UnifiedHeadroom.LimitUnits(v.Account.Equity,authority.RiskState.Peak,
        v.Account.OpenRisk+v.Account.ReservedRisk,costUnit,riskUnit,step,desired,adaptiveUnifiedHeadroom);
    double minimum=Math.Max(step,s.VolumeInUnitsMin);
    if(minimum==s.VolumeInUnitsMin&&desired<minimum&&requested>=minimum&&FitsCp85Minimum(v.Account,positions,symbols,symbol,false,
        minimum,riskUnit,costUnit,s.Ask/s.Leverage,effectiveCap,effective.MarginCap,feeFactor)){
      desired=minimum;
      freeze=structural.Freeze;
    }
    if(symbol=="XAUUSD"&&v.Account.At.UtcDateTime<Cp81XauMinimumUntil&&
       desired<minimum&&requested>=minimum&&v.Account.ReservedPositions==0&&
       !authority.RiskState.Halted&&!positions.Any(p=>p.SymbolName==symbol)&&
       UnifiedHeadroom.FitsQualifiedMinimum(v.Account.Equity,authority.RiskState.Peak,
           v.Account.OpenRisk+v.Account.ReservedRisk,minimum*costUnit,minimum*riskUnit)){
      desired=minimum;
      cp81MinimumSizingCalls++;
    }
    if(symbol=="XAUUSD"&&v.Account.At.UtcDateTime<QualifiedXauRecoveryUntil&&
       desired<minimum&&requested>=minimum&&v.Account.ReservedPositions==0&&
       v.Account.Margin==0&&v.Account.OpenRisk==0&&!authority.RiskState.Halted&&
       SeedController.FitsMinimumRecovery(v.Account.Equity,authority.RiskState.Peak,
           v.Account.Positions,minimum*costUnit,minimum*riskUnit)){
      desired=minimum;
      unifiedXauRecoverySizes++;
    }
  }
  return GrowthEnvelope.Size(effective,v.Account,authority.RiskState,new GrowthCapacityInput"""),
        ("   decimal safeCapital=seed?capital-(decimal)(volume*costUnit):capital;",
         """   double desiredVolume=volume;
   bool singleBudget=structural.Applies(authority.RiskState,HasStructuralEvidence(symbol,at,seed));
   double structuralCap=seed?Math.Min(.04,cap):cap;
   double structuralMargin=growth?GrowthMargin(a.Equity):.5;
   bool cp85Admission=false;
   if(growth&&structural.EvidenceMinimum&&volume==s.VolumeInUnitsMin){
    var mark=View(now,a,positions,symbols,pending,feeFactor).Account;
    cp85Admission=UnifiedHeadroom.LimitUnits(mark.Equity,authority.RiskState.Peak,
        mark.OpenRisk+mark.ReservedRisk,costUnit,(double)riskUnit,s.VolumeInUnitsStep,volume,
        adaptiveUnifiedHeadroom)<volume;
   }
   if(singleBudget)structuralChecks++;
   if(singleBudget&&seed){
    var mark=View(now,a,positions,symbols,pending,feeFactor).Account;
    desiredVolume=structural.Limit(mark,authority.RiskState,Math.Min(volume,s.VolumeInUnitsMax),
        s.VolumeInUnitsMin,s.VolumeInUnitsStep,(double)riskUnit,costUnit,s.Ask/s.Leverage,
        positions.Where(p=>p.SymbolName==symbol).Sum(p=>PositionRisk(p,symbols,feeFactor)),
        structuralCap,structuralMargin);
    if(desiredVolume<s.VolumeInUnitsMin)return Deny("STRUCTURAL_MINIMUM_OR_BUDGET");
   }
   else if(seed&&!structural.GrowthOnly&&unifiedHeadroom&&!minimumRecovery){
    var mark=View(now,a,positions,symbols,pending,feeFactor).Account;
    desiredVolume=UnifiedHeadroom.LimitUnits(mark.Equity,authority.RiskState.Peak,
        mark.OpenRisk+mark.ReservedRisk,costUnit,(double)riskUnit,s.VolumeInUnitsStep,volume,adaptiveUnifiedHeadroom);
    if(unifiedJointBudget){
     double dd=authority.RiskState.Drawdown;
     double nativeScale=dd<.20?1:dd<.30?.75:.35;
     double tierUnits=s.NormalizeVolumeInUnits(volume*nativeScale,RoundingMode.Down);
     desiredVolume=Math.Min(desiredVolume,tierUnits);
     unifiedJointBudgetAttempts++;
    }
    if(desiredVolume<s.VolumeInUnitsMin){
     if(!FitsCp85Minimum(mark,positions,symbols,symbol,true,s.VolumeInUnitsMin,
         (double)riskUnit,costUnit,s.Ask/s.Leverage,structuralCap,structuralMargin,feeFactor))
      return Deny("UNIFIED_FREEZE_HEADROOM");
     cp85Admission=true;
     desiredVolume=s.VolumeInUnitsMin;
    }
   }
   decimal safeCapital=seed?capital-(decimal)(desiredVolume*costUnit):capital;"""),
        ("new CapacityRequest((decimal)volume,riskUnit,seed?safeCapital",
         "new CapacityRequest((decimal)desiredVolume,riskUnit,seed?safeCapital"),
        ("double absoluteSeedStop,out double admittedVolume){",
         "double absoluteSeedStop,out double admittedVolume,bool minimumRecovery=false){"),
        ("   var proposal=new OrderProposal", """   if(minimumRecovery&&(!seed||authority.RiskState.Halted||pending!=0||a.Margin!=0||
       volume!=s.VolumeInUnitsMin||!SeedController.FitsMinimumRecovery(a.Equity,
           authority.RiskState.Peak,positions.Count,volume*costUnit,volume*(double)riskUnit)))
       return Deny("UNIFIED_MINIMUM_RECOVERY_BUDGET");
   var proposal=new OrderProposal"""),
        ('   if(!authority.MarkSubmitted(id,now))', """   if(singleBudget&&!StructuralRecovery.Fits(v.Account,authority.RiskState,volume,
       (double)riskUnit,costUnit,(double)result.Plan.IncrementalMargin/volume,
       positions.Where(p=>p.SymbolName==symbol).Sum(p=>PositionRisk(p,symbols,feeFactor)),
       Math.Min(structuralCap,cap),structuralMargin,structural.Freeze,structural.Halt)){
    authority.ConfirmRejected(id,false);return Deny("STRUCTURAL_POST_COST_BUDGET");
   }
   if(cp85Admission&&(volume!=s.VolumeInUnitsMin||!FitsCp85Minimum(v.Account,positions,symbols,symbol,seed,
       volume,(double)riskUnit,costUnit,(double)result.Plan.IncrementalMargin/volume,
       Math.Min(structuralCap,cap),structuralMargin,feeFactor))){
    authority.ConfirmRejected(id,false);return Deny("CP85_POST_COST_BUDGET");
   }
   if(!authority.MarkSubmitted(id,now))"""),
        ("   admittedVolume=volume;if(volume<requestedVolume)resized++;", """   if(growth&&symbol=="XAUUSD"&&at<QualifiedXauRecoveryUntil&&volume==s.VolumeInUnitsMin&&
       UnifiedHeadroom.LimitUnits(v.Account.Equity,authority.RiskState.Peak,
           v.Account.OpenRisk+v.Account.ReservedRisk,costUnit,(double)riskUnit,s.VolumeInUnitsStep,volume,
           adaptiveUnifiedHeadroom)<s.VolumeInUnitsMin)
      unifiedXauRecoveryAdmitted++;
   if(growth&&symbol=="XAUUSD"&&at<Cp81XauMinimumUntil&&volume==s.VolumeInUnitsMin&&
       UnifiedHeadroom.LimitUnits(v.Account.Equity,authority.RiskState.Peak,
           v.Account.OpenRisk+v.Account.ReservedRisk,costUnit,(double)riskUnit,s.VolumeInUnitsStep,volume,
           adaptiveUnifiedHeadroom)<volume)
      cp81MinimumAdmissions++;
   if(singleBudget){
     structuralApproved++;
     structuralApprovalsBySymbol[symbol]=structuralApprovalsBySymbol.GetValueOrDefault(symbol)+1;
     if(authority.RiskState.Drawdown>=.45)structuralAboveLegacyFreeze++;
   }
   if(cp85Admission)cp85RecoveryPending.Add(id,1-a.Equity/authority.RiskState.Peak);
   admittedVolume=volume;if(volume<requestedVolume)resized++;"""),
        ("safeCapital*.5m:capital*.5m,1),growth);",
         "safeCapital*.5m:capital*.5m,1),growth||minimumRecovery||singleBudget||cp85Admission);"),
        ("  accepted++;", """  if(cp85RecoveryPending.Remove(id,out double drawdown))
   cp85RecoveryFills.Add(new(pos.Label,pos.EntryTime,pos.SymbolName,pos.VolumeInUnits,drawdown));
  accepted++;"""),
    ])
    rewrite(native / "GrowthEnvelope.cs", [
        ("bool protectFreezeHeadroom=false){", "bool protectFreezeHeadroom=false,double freezeDrawdown=.45){"),
        ("state.Drawdown>=.45||", "state.Drawdown>=freezeDrawdown||"),
        ("if(dd>=.45)return 0;", "if(dd>=freezeDrawdown)return 0;"),
        ("double scale=Scale(dd);", "double scale=Environment.GetEnvironmentVariable(\"RESEARCH_CP88_GROWTH_ONLY\")==\"1\"?1:Scale(dd);"),
    ])
    rewrite(native / "CP51Allocator.cs", [
        ("    public double Cap(", """    internal bool HasPersistentLoss(string symbol, DateTime at)
    {
        if(!history.TryGetValue(symbol,out var h))
            return false;
        var v=h.Where(x=>x.Available<at).TakeLast(24).ToArray();
        return v.Length==24 && v.Average(x=>x.LogContribution)<0 &&
            v.TakeLast(12).Average(x=>x.LogContribution)<0;
    }
    public double Cap("""),
    ])
    rewrite(native / "AdaptiveGrowthBrain.cs", [
        ("int Hold);", "int Hold,bool Overnight=false);"),
        ("if(!btc){var dailyClose=", "if(!btc&&!a.Overnight){var dailyClose="),
        ("*cost:0;\n    return (r.At.AddMinutes(1)", """*cost:
     a.Overnight?Math.Max(0,r.Roll-first.Roll)*cost:0;
    return (r.At.AddMinutes(1)"""),
        (" static List<Market> MarketHistory(Data d){",
         """ internal static (DateTime Available,int Regime,int TrendDirection)[] UnifiedMarketHistory(Data data) =>
  MarketHistory(data).Select(row=>(row.Available,row.Regime,
      row.Trend>.5?1:row.Trend<-.5?-1:0)).ToArray();


 internal static IEnumerable<UnifiedXauEdge.Evidence> UnifiedXauEvidence(Data data, Tape tape,
     (DateTime Available, int Regime, int TrendDirection)[] market) {
  var signals = tape.Signals.Values.Select(v => (X.Signal)v.Signal).ToDictionary(v => v.AtUtc);
  var ideas = signals.Values.Select(v => {
   var contract = EntryFamilies.XauContract(RP.X(X.FrozenContract.Xau),v.Origin,v.Side);
   return new Idea(v.AtUtc,v.Side,v.Atr,v.Anchor,contract.StopAtrMultiplier,contract.TargetR,
       contract.HoldMinutes,ResearchXau.HoldsOvernight(v.Origin));
  });
  int cursor = 0, regime = 0;
  var keys = new Dictionary<DateTime, UnifiedXauEdge.Key>();
  foreach (var signal in signals.Values.OrderBy(v => v.AtUtc)) {
   while (cursor < market.Length && market[cursor].Available <= signal.AtUtc)
    regime = market[cursor++].Regime;
   keys.Add(signal.AtUtc,new UnifiedXauEdge.Key(signal.Origin,signal.Side,regime));
  }
  foreach (var outcome in BuildShadow(data,ideas,"XAUUSD"))
   yield return new(keys[outcome.Entry],outcome.Entry,outcome.Closed,outcome.Normal,outcome.Stress);
 }

 static List<Market> MarketHistory(Data d){"""),
    ])
    rewrite(tree / "source/PortfolioHost.cs", [
        ("    internal bool NoForeignExposure() => !PendingOrders.Any() && Positions.All(p=>",
         """#if REPLAY
    internal Func<long, bool>? UnifiedSeedOwner { get; set; }
#endif
    internal bool NoForeignExposure() => !PendingOrders.Any() && Positions.All(p=>
#if REPLAY
        (UnifiedSeedOwner?.Invoke(p.Id) == true && p.Label?.StartsWith("RZSEED|",StringComparison.Ordinal) == true) ||
#endif"""),
    ])
    robot = tree / "source/xau/RizanRobot.cs"
    rewrite(robot, [
        ("public abstract class RizanRobot :", "public abstract partial class RizanRobot :"),
        ("        XauBatchExecution.Accept(ExecutionContract,b,_state.PendingStage,p.EntryPrice,quantity,Math.Abs(p.Commissions));ClearPending();",
         """        XauBatchExecution.Accept(ExecutionContract,b,_state.PendingStage,p.EntryPrice,quantity,Math.Abs(p.Commissions));
#if REPLAY
        if (_state.PendingStage==1 && b.ResearchProtectedStageBudget>0)
        {
            ResearchProtectedAddAudit?.Invoke("FilledOrders",1);
            ResearchProtectedAddAudit?.Invoke("FilledVirtualChildren",quantity);
        }
#endif
        ClearPending();"""),
    ])
    shutil.copyfile(HERE / "ResearchXauProtectedAdd.cs", robot.with_name("ResearchXauProtectedAdd.cs"))
    text = robot.read_text()
    begin = text.index("        var side=s.Side==1 ? TradeType.Buy : TradeType.Sell;double entry=", text.index("    private void PrepareBasket"))
    end = text.index("        _state.LastSignalUtc=s.AtUtc;Changed();", begin)
    build = text[begin:end].replace("ExecutionContract", "executionContract").replace("        var b=FrozenCore.StartBasket", "        return FrozenCore.StartBasket")
    text = text[:begin] + "        var b=BuildPreparedBasket(s,now,ExecutionContract,expandChildren);\n" + text[end:]
    original_prepare = "    private void PrepareBasket(Signal s,DateTime now)"
    if text.count(original_prepare) != 1:
        raise ValueError("XAU prepare anchor mismatch")
    text = text.replace(original_prepare, """    private void PrepareBasket(Signal s,DateTime now) => PrepareBasketCore(s,now,false);
    private void PrepareBasketCore(Signal s,DateTime now,bool expandChildren)""")
    needle = "    private void QueueStage(int stage,double fill)"
    helper = """    private Basket? BuildPreparedBasket(Signal s, DateTime now, FrozenContract executionContract, bool expandChildren)
    {
#if REPLAY
        if (expandChildren)
            executionContract = executionContract with { BalanceStepUsd = executionContract.BalanceStepUsd * .5 };
#endif
""" + build.replace("        return FrozenCore.StartBasket", "        var basket=FrozenCore.StartBasket") + """#if REPLAY
        if (basket != null)
            basket.ResearchExpandedChildren = expandChildren;
#endif
        return basket;
    }
#if REPLAY
    internal double UnifiedChildUnits => Contract.ChildUnits;
    internal void PrepareUnifiedExpandedBasket(Signal s, DateTime now) => PrepareBasketCore(s,now,true);
    internal Basket? PreviewUnifiedBasket(Signal s, DateTime now, bool expandChildren = false)
    {
        if (!Symbol.MarketHours.IsOpened(now) || !EntryFamilies.ValidOrigin(s.Origin) ||
            now<_state.XauResumeUtc || Symbol.Ask-Symbol.Bid>1.5 ||
            (_state.XauDay==s.AtUtc.AddHours(7).Date && _state.XauDaySignals>=6))
            return null;
        var contract = EntryFamilies.XauContract(Contract with {
            RiskFraction=Math.Min(Contract.RiskFraction,RiskCap), Slip=.10, CommissionPerSide=.06
        },s.Origin,s.Side);
        return BuildPreparedBasket(s,now,contract,expandChildren);
    }
#endif
"""
    if text.count(needle) != 1:
        raise ValueError("XAU basket anchor mismatch")
    robot.write_text(text.replace(needle, helper + needle))
    rewrite(native / "CP34BExecution.cs", [
        (" internal static bool Enabled {", """ internal static bool UnifiedRecovery=>
  Environment.GetEnvironmentVariable("RESEARCH_V8_UNIFIED")=="btc-recovered-low";
 internal static bool Enabled {"""),
        ('var s=Environment.GetEnvironmentVariable("RESEARCH_CP34B_BTC")??"0";',
         'if(UnifiedRecovery)return true; var s=Environment.GetEnvironmentVariable("RESEARCH_CP34B_BTC")??"0";'),
        ('internal static string CapMode=>Environment.GetEnvironmentVariable("RESEARCH_CP34C_RECOVERED_CAP")??"BASE";',
         'internal static string CapMode=>UnifiedRecovery?"LOW":Environment.GetEnvironmentVariable("RESEARCH_CP34C_RECOVERED_CAP")??"BASE";'),
    ])
    rewrite(native / "ResearchBtc.cs", [
        ('if((!global::Rizan.V5.DiagnosticWallet.Enabled&&!CP34BExecution.FullRecovered)||',
         'if((!global::Rizan.V5.DiagnosticWallet.Enabled&&!CP34BExecution.FullRecovered&&!CP34BExecution.UnifiedRecovery)||'),
    ])
    rewrite(tree / "source/BtcEngine.cs", [
        ("    internal void Enter(BtcSignal s,DateTime now){", """#if REPLAY
    internal bool OwnsUnifiedBtcOrder(string label) =>
        label == Prefix + "|" + state.EntryAt.Ticks ||
        label.StartsWith(Prefix + "|" + state.EntryAt.Ticks + "|", StringComparison.Ordinal);

    internal (double Entry,double Distance,double TargetDistance,DateTime Expiry,double Units)?
        PreviewUnifiedBtcBasket(BtcSignal s, DateTime now)
    {
        if (!replay || !RecoveryReady || s.At>now || now>s.At.AddSeconds(5) ||
            s.At<=state.LastSignal || Owned.Any() || ResearchBatchQueued ||
            !Host.PortfolioReady || !Host.NoForeignExposure() ||
            !BtcWeekendPolicy.CanEnter(now,weekClose,marketOpen,state.WeekendLockUntil) ||
            !EntryFamilies.ValidBtcOrigin(s.Origin) ||
            (CP34BExecution.IsRecovered(s.Origin) &&
             (!CP34BExecution.UnifiedRecovery || !CP34BExecution.Cooldown(cp34bFlatAt,now))))
            return null;
        int side = s.Side;
        double entry = (side>0 ? Symbol.Ask : Symbol.Bid) + side*Symbol.Bid*.0001;
        double dist = CP34BExecution.Stop(s.Origin,s.Atr,(side>0?RP.C.BtcBuyStop:RP.C.BtcSellStop)*s.Atr);
        if (!double.IsFinite(entry) || entry<=0 || !double.IsFinite(dist) || dist<=0 ||
            entry-side*dist<=0 || side*(entry-s.Reference)>.5*s.Atr)
            return null;
        double risk=(side>0?.23:.18)*RP.C.BtcRisk;
        if (EntryFamilies.IsAdded(s.Origin))
            risk=Math.Min(risk,.025);
        risk=CP34BExecution.Limit(s.Origin,risk)*EarlyRiskPolicy.Factor(Instrument,now,Account.Balance);
        double value=Symbol.PipValue/Symbol.PipSize;
        if (!double.IsFinite(value) || value<=0)
            return null;
        double amount=Math.Min(100,Math.Min(Account.Balance,Account.Equity)*risk/(dist+.0011*entry));
        double units=Symbol.NormalizeVolumeInUnits(Math.Floor(amount/.01+1e-12)*.01/value,RoundingMode.Down);
        units=Host.CapBtc(this,units,dist,entry,side,value);
        if (units<Symbol.VolumeInUnitsMin || units*value<.01)
            return null;
        double r=CP34BExecution.Target(s.Origin,s.Origin==EntryFamilies.BtcH4Compress32?8d:
            (side>0?RP.C.BtcBuyTarget:RP.C.BtcSellTarget));
        DateTime expiry=s.At.AddHours(CP34BExecution.Hours(s.Origin,side>0?RP.C.BtcBuyHours:RP.C.BtcSellHours));
        if (weekClose.HasValue && expiry>weekClose.Value.AddMinutes(-BtcWeekendPolicy.FlattenMinutes))
            expiry=weekClose.Value.AddMinutes(-BtcWeekendPolicy.FlattenMinutes);
        return (entry,dist,dist*r,expiry,Math.Min(units,Symbol.VolumeInUnitsMax));
    }
#endif
    internal void Enter(BtcSignal s,DateTime now){"""),
    ])
    rewrite(tree / "source/eur/RizanRobot.cs", [
        ("    private void QueueStage(int stage,double fill)", """#if REPLAY
    internal double UnifiedEurChildUnits => Contract.ChildUnits;
    internal Basket? PreviewUnifiedEurBasket(Signal s, DateTime now, double fast, double slow)
    {
        if (!Symbol.MarketHours.IsOpened(now) || Symbol.Ask-Symbol.Bid>.00022)
            return null;
        if (Contract.Hash==F0245Policy.ConfigHash)
            s=F0245Policy.ExecutionSignal(s);
        var side=s.Side==1 ? TradeType.Buy : TradeType.Sell;
        double margin=Symbol.GetEstimatedMargin(side,Contract.ChildUnits);
        double adjustment=Math.Min(FrozenCore.EurScale(new EurState{Fast=fast,Slow=slow}),s.AsiaExtra ? .1 : 1) *
            EarlyRiskPolicy.Factor(Contract.Symbol,now,Account.Balance);
        var start=Batch ? EurBatchExecution.Start :
            (Func<FrozenContract,Signal,double,double,double,double,double,double,double,double,Basket?>) FrozenCore.StartBasket;
        return start(Contract,s,Quote(s.Side),Account.Balance,Account.Equity,Account.FreeMargin,
            Account.Margin,margin,adjustment,_state.PeakEquity);
    }
#endif
    private void QueueStage(int stage,double fill)"""),
    ])
    d1_path = "research/8962_equity_capacity_v4_20261201/HandoffGate/D1HandoffGate.cs"
    d1_pin = "cf614945f66a515cdf964b294b068dad2a2ce08c"
    d1 = subprocess.check_output(["git", "-C", str(HERE), "show", f"{d1_pin}:{d1_path}"])
    (native/"D1HandoffGate.cs").write_bytes(d1)
    for filename in ("UnifiedXauVintageContext.cs", "UnifiedXauD1Context.cs", "UnifiedSeedReplay.cs", "UnifiedReplaySelfTest.cs", "UnifiedXauBasket.cs", "UnifiedBtcBasket.cs", "UnifiedEurBasket.cs", "UnifiedHeadroom.cs", "UnifiedXauEdge.cs", "UnifiedIntraminutePath.cs", "StructuralRecovery.cs"):
        shutil.copy2(HERE / filename, native / filename)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tree", type=Path)
    apply(parser.parse_args().tree)
