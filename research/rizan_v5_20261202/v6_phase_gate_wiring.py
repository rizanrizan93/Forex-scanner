"""Wire existing CausalPhasePolicy into the actual CP56 build, after CP56 overlays.
No changes to any financial settings, and the original off mode stays neutral.
"""
from pathlib import Path
import shutil,sys
d=Path(sys.argv[1])/'native_replay';src=Path(__file__).resolve().parent
for n in ('CausalPhaseCapital.cs','V6PhaseGate.cs'):
 assert not (d/n).exists(),n
 shutil.copy2(src/n,d/n)
def edit(p,a,b):
 s=p.read_text();assert s.count(a)==1,(p.name,a,s.count(a));p.write_text(s.replace(a,b))
p=d/'AdaptiveGrowthBrain.cs'
# Locate the early-return within Build, not an indentation-sensitive whole line.
s=p.read_text()
start=s.index(' public static void Build(');end=s.index(' public static void Observe(',start)
build=s[start:end]
import re
pattern=r'if\s*\(\s*!Enabled\s*\)\s*return\s*;'
assert len(re.findall(pattern,build))==1,('CP60_BUILD_EARLY_RETURN',build[:1000])
build=re.sub(pattern,'V6PhaseGate.Reset();\n  if(!Enabled&&!V6PhaseGate.Enabled)return;',build,count=1)
p.write_text(s[:start]+build+s[end:])
edit(p,' public static void SelfTest(){',''' public static (bool Ready,DateTime LastClosed) V6Readiness(DateTime at){
  var newest=DateTime.MinValue;
  foreach(var symbol in new[]{"XAUUSD","EURUSD","BTCUSD"}){
   if(daily.TryGetValue((symbol,at.Date),out var q)&&q.Count>=32&&q.Long>.05&&q.Short>=0&&!q.Decay&&q.Regime!=3&&q.Novelty<4&&q.LastClosed<at.Date&&q.LastClosed>=at.Date.AddDays(-30)&&q.LastClosed>newest)newest=q.LastClosed;
  }
  return (newest!=DateTime.MinValue,newest);
 }
 public static void SelfTest(){''')
p=d/'SeedController.cs'
edit(p,'if(c.HandoffGate!="off"){','if(c.HandoffGate!="off"&&!V6PhaseGate.Enabled){')
edit(p,'if(gateDays==null||gateDays.Contains(at.Year*10000+at.Month*100+at.Day)){graduated=at;',
'if(V6PhaseGate.Enabled?V6PhaseGate.Allow(at,host.Account.Balance,host.Account.Equity,peak,host.Positions.Count,host.PendingOrders.Count,host.PortfolioReady&&host.NoForeignExposure(),Goal):(gateDays==null||gateDays.Contains(at.Year*10000+at.Month*100+at.Day))){graduated=at;')
edit(p,'HandoffGate=c?.HandoffGate??"off",','HandoffGate=V6PhaseGate.Enabled?"V6_MATURE_READINESS":c?.HandoffGate??"off",')
p=d/'Replay.cs'
edit(p,'AdaptiveGrowthBrain.Finish();if(V5ReplayGate.Enabled)','AdaptiveGrowthBrain.Finish();if(V6PhaseGate.Enabled)File.WriteAllText(args[2]+".v6_phase.json",JsonSerializer.Serialize(V6PhaseGate.Audit()));if(V5ReplayGate.Enabled)')
edit(p,'if(args.Length==1&&args[0]=="--cp51-selftest")','if(args.Length==1&&args[0]=="--v6-phase-selftest"){V6PhaseGate.SelfTest();return;}\n  if(args.Length==1&&args[0]=="--cp51-selftest")')
print("V6_PHASE_GATE_WIRED_ON_ACTUAL_CP56_BUILD")
