"""Opt-in synchronous fill gate with seed-only sizing. Off mode must retain original receipt."""
from pathlib import Path
import sys,shutil
d=Path(sys.argv[1])/'native_replay'
src=Path(__file__).resolve().parent
for name in ('PortfolioRiskGovernor.cs','BrokerCapacityPlanner.cs','OrderAuthority.cs','GrowthEnvelope.cs','V5ReplayGate.cs'):
 shutil.copy2(src/name,d/name)
p=d/'ApiStubs.cs'
def edit(a,b):
 s=p.read_text()
 assert s.count(a)==1,(a[:100],s.count(a))
 p.write_text(s.replace(a,b))
edit('public int Requests,Closes;', 'internal readonly V5ReplayGate? V5Gate=V5ReplayGate.Enabled?new V5ReplayGate():null;public int Requests,Closes;')
edit('  Requests++;BeforeMarketFill?.Invoke();', '''  double v5SeedStop=double.NaN;
  if(V5Gate!=null&&(label.StartsWith("RZSEED|",StringComparison.Ordinal)||(V5ReplayGate.GrowthEnabled&&symbol!="BTCUSD"))){
   var before=Symbols.GetSymbol(symbol);int d=side==TradeType.Buy?1:-1;
   double beforeSlip=(symbol=="BTCUSD"?before.Bid*.0001:symbol=="XAUUSD"?.05:.00001)*FeeFactor;
   v5SeedStop=(d>0?before.Ask:before.Bid)+(label.StartsWith("RZSEED|",StringComparison.Ordinal)?d*beforeSlip:0)-d*sl*before.PipSize;
  }
  Requests++;BeforeMarketFill?.Invoke();''')
edit('  var pos=new Position{EntryTime=Server.TimeInUtc,Id=Requests,', '  string? v5Id=null;if(V5Gate!=null){v5Id=Requests.ToString(System.Globalization.CultureInfo.InvariantCulture);Mark();if(!V5Gate.Admit(v5Id,Server.TimeInUtc,Account,Positions,Symbols,PendingOrders.Count,side,symbol,volume,sl,slip,feeUnit,actualVolume,FeeFactor,label,v5SeedStop,out var approvedVolume))return new(){IsSuccessful=false,Error="V5_ADMISSION_DENIED"};actualVolume=approvedVolume;LastVolume=approvedVolume;}\n  var pos=new Position{EntryTime=Server.TimeInUtc,Id=Requests,')
edit('Positions.Add(pos);Account.Balance-=actualVolume*feeUnit;Mark();return new(){Position=pos};', 'Positions.Add(pos);Account.Balance-=actualVolume*feeUnit;Mark();if(V5Gate!=null)V5Gate.Fill(v5Id!,Server.TimeInUtc,Account,Positions,Symbols,PendingOrders.Count,pos,FeeFactor);return new(){Position=pos};')
edit('if(Positions.Count==0){Account.Equity=Account.Balance;Account.Margin=0;return;}', 'if(Positions.Count==0){Account.Equity=Account.Balance;Account.Margin=0;V5Gate?.Observe(Server.TimeInUtc,Account.Balance,Account.Equity);return;}')
edit('Account.Equity=Account.Balance+pnl;Account.Margin=margin;', 'Account.Equity=Account.Balance+pnl;Account.Margin=margin;V5Gate?.Observe(Server.TimeInUtc,Account.Balance,Account.Equity);')
p=d/'Replay.cs'
edit('var result=engine.Run();AdaptiveGrowthBrain.Finish();','var result=engine.Run();AdaptiveGrowthBrain.Finish();if(V5ReplayGate.Enabled)File.WriteAllText(args[2]+".v5_gate.json",JsonSerializer.Serialize(engine.V5Audit()));')
edit(' public object? Summary;', ' public object? Summary;\n public object? V5Audit()=>host.V5Gate?.Audit();')
print("V5_NATIVE_REJECT_ONLY_PATCH_APPLIED")

# Research-only integration at the incumbent's pre-intent quantity sizing.
p=d.parent/'source'/'PortfolioHost.cs'
edit('        if(lo<requested)PortfolioBudgetBlocks++;\n        return lo;', '''#if REPLAY
        if(V5Gate!=null&&V5ReplayGate.GrowthEnabled&&lo>0){
            Mark();
            double approved=V5Gate.Preflight(Server.TimeInUtc,Account,Positions,Symbols,PendingOrders.Count,caller.Instrument,lo*childUnits,childUnits,perChildRisk/childUnits,FeeFactor);
            lo=Math.Min(lo,(int)Math.Floor(approved/childUnits+1e-8));
        }
#endif
        if(lo<requested)PortfolioBudgetBlocks++;
        return lo;''')
edit('        units=lo*sym.VolumeInUnitsStep;\n        return Math.Max(0,units);', '''        units=lo*sym.VolumeInUnitsStep;
#if REPLAY
        if(V5Gate!=null&&V5ReplayGate.GrowthEnabled&&units>0){
            Mark();units=V5Gate.Preflight(Server.TimeInUtc,Account,Positions,Symbols,PendingOrders.Count,"BTCUSD",units,sym.VolumeInUnitsStep,value*(distance+price*.0012),FeeFactor);
        }
#endif
        return Math.Max(0,units);''')
# The stub can prove V5_ADMISSION_DENIED before creation of a position.
# ONLY the simulator may interpret this specific locally generated response as
# a definite no-fill. All real/unknown broker errors retain quarantine behavior.
for leg in ('xau','eur'):
 p=d.parent/'source'/leg/'RizanRobot.cs'
 edit('        if(!trade.IsSuccessful||trade.Position==null){Quarantine("BATCH_ORDER_RESULT_UNCERTAIN_OR_REJECTED:"+trade.Error);return;}','''#if REPLAY
        if(V5ReplayGate.GrowthEnabled&&!trade.IsSuccessful&&trade.Position==null&&trade.Error=="V5_ADMISSION_DENIED"){
            ClearPending();CancelQueue();_status="V5_SIMULATOR_DEFINITE_DENIAL";Changed();Persist();return;
        }
#endif
        if(!trade.IsSuccessful||trade.Position==null){Quarantine("BATCH_ORDER_RESULT_UNCERTAIN_OR_REJECTED:"+trade.Error);return;}''')
p=d.parent/'source'/'BtcEngine.cs'
edit('        if(!result.IsSuccessful||result.Position==null){state.Fault=true;throw new Exception("BTC_ORDER_NOT_CONFIRMED");}', '''#if REPLAY
        if(V5ReplayGate.GrowthEnabled&&!result.IsSuccessful&&result.Position==null&&result.Error=="V5_ADMISSION_DENIED"){
            state.Sending=false;state.BatchActive=false;state.BatchRemaining=0;Save();return true;
        }
#endif
        if(!result.IsSuccessful||result.Position==null){state.Fault=true;throw new Exception("BTC_ORDER_NOT_CONFIRMED");}''')
edit('        if(!result.IsSuccessful||result.Position==null){state.Fault=true;Save();throw new InvalidOperationException("BTC_BATCH_ORDER_UNCONFIRMED");}', '''#if REPLAY
        if(V5ReplayGate.GrowthEnabled&&!result.IsSuccessful&&result.Position==null&&result.Error=="V5_ADMISSION_DENIED"){
            state.Sending=false;CancelResearchQueue();Save();return;
        }
#endif
        if(!result.IsSuccessful||result.Position==null){state.Fault=true;Save();throw new InvalidOperationException("BTC_BATCH_ORDER_UNCONFIRMED");}''')
print("V5_NATIVE_GROWTH_PREFLIGHT_PATCH_APPLIED")

# Optional isolated diagnostic wallet. Default 100 is exactly the incumbent
# basis. Reject an attempt to combine synthetic initial balance and Seed.
p=d/'Replay.cs'
edit('var engine=new Simulation(scenario,xdata,edata,xtape,etape,bdata,selectedBtc);','if(global::Rizan.V5.DiagnosticWallet.Enabled&&profile.Seed!=null)throw new Exception("V5_DIAGNOSTIC_REQUIRES_GROWTH_ONLY");var engine=new Simulation(scenario,xdata,edata,xtape,etape,bdata,selectedBtc);')
edit('double lastCash=100;', 'double lastCash=global::Rizan.V5.DiagnosticWallet.Initial;')
edit('units=1,navPeak=100,navDD;double minimumEquity=100;','units=1,navPeak=global::Rizan.V5.DiagnosticWallet.Initial,navDD;double minimumEquity=global::Rizan.V5.DiagnosticWallet.Initial;')
edit('double peak=100,dd,closedPeak=100,','double peak=global::Rizan.V5.DiagnosticWallet.Initial,dd,closedPeak=global::Rizan.V5.DiagnosticWallet.Initial,')
edit('host.BeforeMarketFill=WaitForBroker;host.CreateEngines();','host.Account.Balance=host.Account.Equity=global::Rizan.V5.DiagnosticWallet.Initial;host.BeforeMarketFill=WaitForBroker;host.CreateEngines();')
edit('double previous=100;','double previous=global::Rizan.V5.DiagnosticWallet.Initial;')
edit('Math.Abs(100+cashFlows.Sum','Math.Abs(global::Rizan.V5.DiagnosticWallet.Initial+cashFlows.Sum')
edit('TotalContributions=100+cashFlows.Sum','TotalContributions=global::Rizan.V5.DiagnosticWallet.Initial+cashFlows.Sum')
edit('TradingPnl=host.Account.Balance-100-cashFlows.Sum','TradingPnl=host.Account.Balance-global::Rizan.V5.DiagnosticWallet.Initial-cashFlows.Sum')
p=d/'ReplaySizing.cs'
edit('balance=peak=100;','balance=peak=global::Rizan.V5.DiagnosticWallet.Initial;')
edit('InitialCash=100,','InitialCash=global::Rizan.V5.DiagnosticWallet.Initial,')
p=d/'ReplayDiagnostics.cs'
edit('double peak=100,','double peak=global::Rizan.V5.DiagnosticWallet.Initial,')
print("V5_ISOLATED_DIAGNOSTIC_WALLET_PATCH_APPLIED")

# CP19 optional audit-only correction: pinned Record(Leg) omitted the XAU
# basket's actual Origin, so the Trade default GUARD47 was always written.
# This changes no settlement amount, decision, risk or order timing. Off is neutral.
p=d/'Replay.cs'
edit('RecordV5(new((DateTime)b.AtUtc,at,l.Symbol,pnl,host.Account.Balance,children,l.EntryBalance,accepted));', 'RecordV5(new((DateTime)b.AtUtc,at,l.Symbol,pnl,host.Account.Balance,children,l.EntryBalance,accepted,l.IsXau&&Environment.GetEnvironmentVariable("RESEARCH_V5_ORIGIN_AUDIT")=="1"?(string)b.Origin:"GUARD47"));')
print("V5_CP19_OPTIONAL_XAU_ORIGIN_AUDIT_PATCH_APPLIED")

# CP23-27 opt-in family-level causal router. Preserve all legacy off behavior.
for name in ('CausalFamilyCore.cs','CausalFamilyRouter.cs'):
 shutil.copy2(src/name,d/name)
p=d/'ResearchShadowRouter.cs'
edit('        if(!Enabled)return candidates;', '''        if(CausalFamilyRouter.Enabled){
            if(!btc)CausalFamilyRouter.Expand(data,candidates);
            return CausalFamilyRouter.Select(data,candidates,btc);
        }
        if(!Enabled)return candidates;''')
p=d.parent/'source'/'EntryFamilies.cs'
edit('origin==XauDisplacement||origin==XauH2Compress32||origin==XauH4Sweep16||origin==XauH4Trend24;', 'origin==XauDisplacement||origin==XauH2Compress32||origin==XauH4Sweep16||origin==XauH4Trend24||origin=="V5_XAU_H4_BEAR24"||origin=="V5_XAU_H2_RANGE_SWEEP"||origin=="V5_XAU_H4_RECOVERY";')
edit('origin==XauH4Trend24 ? c with', '''origin=="V5_XAU_H4_BEAR24" ? c with{RiskFraction=Math.Min(c.RiskFraction,.025),MarginFraction=Math.Min(c.MarginFraction,.25),TargetR=2.5,StopAtrMultiplier=1.5,HoldMinutes=1440,Stages=1,Depths=new[]{0d,-1d,-2d},InitialFraction=1} :
        origin=="V5_XAU_H2_RANGE_SWEEP" ? c with{RiskFraction=Math.Min(c.RiskFraction,.025),MarginFraction=Math.Min(c.MarginFraction,.25),TargetR=2,StopAtrMultiplier=1.5,HoldMinutes=720,Stages=1,Depths=new[]{0d,-1d,-2d},InitialFraction=1} :
        origin=="V5_XAU_H4_RECOVERY" ? c with{RiskFraction=Math.Min(c.RiskFraction,.025),MarginFraction=Math.Min(c.MarginFraction,.25),TargetR=3,StopAtrMultiplier=1.5,HoldMinutes=1440,Stages=1,Depths=new[]{0d,-1d,-2d},InitialFraction=1} :
        origin==XauH4Trend24 ? c with''')
print("V5_CP23_27_CAUSAL_ROUTER_PATCH_APPLIED")

# CP28 champion-plus overlay: the original family router remains champion.
# Select challengers only at noncolliding timestamps; no replacement of incumbent.
p=d/'ResearchShadowRouter.cs'
edit('if(CausalFamilyRouter.Enabled){','if(CausalFamilyRouter.Enabled&&!CausalFamilyRouter.ChampionPlus){')
edit('Console.WriteLine((btc?"BTC":"XAU")+"_CAUSAL_SHADOW_ROUTER candidates="+candidates.Count+" selected="+result.Count);\n        return result;', 'Console.WriteLine((btc?"BTC":"XAU")+"_CAUSAL_SHADOW_ROUTER candidates="+candidates.Count+" selected="+result.Count);\n        return CausalFamilyRouter.AddChallengers(data,result,btc);')
p=d/'Replay.cs'
edit('false,()=>Data.EurTape(edata));','false,()=>Data.EurTape(edata));etape=CausalFamilyRouter.AttachEur(edata,etape);')
edit('l.IsXau&&Environment.GetEnvironmentVariable("RESEARCH_V5_ORIGIN_AUDIT")=="1"?(string)b.Origin:"GUARD47"', 'Environment.GetEnvironmentVariable("RESEARCH_V5_ORIGIN_AUDIT")=="1"?(l.IsXau?(string)b.Origin:CausalFamilyRouter.EurOrigin((DateTime)b.AtUtc)):"GUARD47"')
print("V5_CP28_CHAMPION_PLUS_EUR_PATCH_APPLIED")

# CP29/30 optional read-only shadow evidence for phase/capital policies.
shutil.copy2(src/'CausalPhaseCapital.cs',d/'CausalPhaseCapital.cs')
p=d/'AdaptiveGrowthBrain.cs'
edit('  if(!Enabled&&!V3NativeAudit.Enabled)return;', '  if(!Enabled&&!V3NativeAudit.Enabled&&!ProspectivePhaseGate.Enabled&&Environment.GetEnvironmentVariable("RESEARCH_V5_ADAPTIVE_CAPS")!="1")return;')
edit('  if(!Enabled)return;\n  BuildOne(x,xi,"XAUUSD",stop);','  if(!Enabled&&!ProspectivePhaseGate.Enabled&&Environment.GetEnvironmentVariable("RESEARCH_V5_ADAPTIVE_CAPS")!="1")return;\n  BuildOne(x,xi,"XAUUSD",stop);')
edit(' public static void SelfTest(){',''' static global::Rizan.V5.AllocationEvidence? V5Evidence(string symbol,DateTime at){
  if(!daily.TryGetValue((symbol,at.Date),out var q))return null;
  return new(q.Day,q.LastClosed,q.Count,q.Long,q.Short,q.Decay,q.Regime,q.Novelty);
 }
 public static (bool Ready,DateTime LastClosed) V5Readiness(DateTime at){
  var newest=DateTime.MinValue;
  foreach(var symbol in new[]{"XAUUSD","EURUSD","BTCUSD"}){
   var e=V5Evidence(symbol,at);
   if(e!=null&&e.Samples>=32&&e.Long>.05&&e.Short>=0&&!e.Decay&&e.Regime!=3&&e.Novelty<4&&e.LastClosed<at.Date&&e.LastClosed>=at.Date.AddDays(-30)&&e.LastClosed>newest)newest=e.LastClosed;
  }
  return (newest!=DateTime.MinValue,newest);
 }
 public static double V5Cap(string symbol,DateTime at,double baseline)=>global::Rizan.V5.AdaptiveCapitalBudget.Cap(baseline,at,V5Evidence(symbol,at));
 public static void SelfTest(){''')
p=d/'SeedController.cs'
edit('if(c.HandoffGate!="off"){','if(c.HandoffGate!="off"&&!ProspectivePhaseGate.Enabled){')
edit('if(gateDays==null||gateDays.Contains(at.Year*10000+at.Month*100+at.Day)){graduated=at;', 'if(ProspectivePhaseGate.Enabled?ProspectivePhaseGate.Allow(at,host.Account.Balance,host.Account.Equity,peak,host.Positions.Count,host.PendingOrders.Count,host.PortfolioReady&&host.NoForeignExposure(),Goal):(gateDays==null||gateDays.Contains(at.Year*10000+at.Month*100+at.Day))){graduated=at;')
edit('HandoffGate=c?.HandoffGate??"off",','HandoffGate=ProspectivePhaseGate.Enabled?"V5_PROSPECTIVE":c?.HandoffGate??"off",')
p=d/'Replay.cs'
edit('AdaptiveGrowthBrain.Finish();if(V5ReplayGate.Enabled)', 'AdaptiveGrowthBrain.Finish();if(ProspectivePhaseGate.Enabled)File.WriteAllText(args[2]+".v5_phase.json",JsonSerializer.Serialize(ProspectivePhaseGate.Audit()));if(V5ReplayGate.Enabled)')
print("V5_CP29_30_PROSPECTIVE_PHASE_AND_CAPITAL_PATCH_APPLIED")
