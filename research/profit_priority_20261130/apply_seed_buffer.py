"""Research-only extension of verified V8 SeedController. Legacy profiles remain neutral."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/SeedController.cs'
s=p.read_text()
def once(old,new):
 global s
 assert s.count(old)==1,old
 s=s.replace(old,new,1)
once('record SeedConfig(int Base,int Sl,int Tp,int Hold,int Trend,int Session,int Risk,int Universe,int Day,int Threshold,int Direction=0,bool SeedOnly=false,double HandoffEquity=0);','record SeedModule(int Id,int Sl,int Tp,int Hold,int Risk);\nrecord SeedConfig(int Base,int Sl,int Tp,int Hold,int Trend,int Session,int Risk,int Universe,int Day,int Threshold,int Direction=0,bool SeedOnly=false,double HandoffEquity=0,SeedModule[]? Modules=null,double GuardStart=0,double GuardFactor=.5);')
once('readonly Dictionary<DateTime,List<SeedPoint>> tape=new();readonly HashSet<long> recorded=new();','readonly Dictionary<DateTime,List<SeedPoint>> tape=new();readonly HashSet<long> recorded=new();readonly Dictionary<int,SeedModule> modules=new();')
once('c=SeedSettings.Current;if(c==null)return;','c=SeedSettings.Current;if(c==null)return;if(c.Modules!=null){foreach(var m in c.Modules){if(m.Id<=0||m.Sl<0||m.Sl>=Stops.Length||m.Tp<0||m.Tp>=Targets.Length||m.Hold<0||m.Hold>=Holds.Length||m.Risk<0||m.Risk>3||!modules.TryAdd(m.Id,m))throw new Exception("INVALID_RESEARCH_SEED_MODULE");}}if(!double.IsFinite(c.GuardStart)||c.GuardStart<0||c.GuardStart>=.6||!double.IsFinite(c.GuardFactor)||c.GuardFactor<=0||c.GuardFactor>1)throw new Exception("INVALID_RESEARCH_SEED_GUARD");')
once('if(symbol!=sid||!double.IsFinite(atr)||atr<=0)throw new Exception("SEED_TAPE_INVALID");','if(symbol!=sid||!double.IsFinite(atr)||atr<=0)throw new Exception("SEED_TAPE_INVALID");if(c.Modules!=null&&!modules.ContainsKey(trend>>8))throw new Exception("UNKNOWN_RESEARCH_SEED_MODULE");')
once('foreach(var p in signals){var sym=host.Symbols.GetSymbol(Symbols[p.Symbol]);','foreach(var p in signals){int sl=c.Sl,tp=c.Tp,hold=c.Hold,riskIndex=c.Risk;if(c.Modules!=null){var m=modules[p.Trend>>8];sl=m.Sl;tp=m.Tp;hold=m.Hold;riskIndex=m.Risk;}var sym=host.Symbols.GetSymbol(Symbols[p.Symbol]);')
i=s.index(' public void Enter(DateTime at)')
j=s.index(' public object Audit()',i)
a=s[i:j]
for old,new in [('Stops[c.Sl]','Stops[sl]'),('Targets[c.Tp]','Targets[tp]'),('Holds[c.Hold]','Holds[hold]'),('Risks[c.Risk]','Risks[riskIndex]')]:
 assert old in a,old
 a=a.replace(old,new)
old='double units=sym.NormalizeVolumeInUnits'
assert a.count(old)==1
a=a.replace(old,'if(c.GuardStart>0&&peak>0&&(peak-host.Account.Equity)/peak>=c.GuardStart)risk*=c.GuardFactor;\n   '+old)
s=s[:i]+a+s[j:]
p.write_text(s)
print("Module overlay applied. Legacy profiles remain neutral; module risk <=5%.")

# Optional buffer reserves part of the existing risk/margin sizing budget before submission.
# The original post-fill protection and actual-risk checks are unchanged.
s=p.read_text()
once('double GuardFactor=.5);','double GuardFactor=.5,double EntrySizingBuffer=0);')
once('if(!double.IsFinite(c.GuardStart)','if(!double.IsFinite(c.EntrySizingBuffer)||c.EntrySizingBuffer<0||c.EntrySizingBuffer>.15)throw new Exception("INVALID_SEED_SIZING_BUFFER");if(!double.IsFinite(c.GuardStart)')
once('Math.Min(sym.VolumeInUnitsMax,Math.Min(reference*risk/(perRisk+risk*entryCost),reference*.5/(marginUnit+.5*entryCost)))','(1-c.EntrySizingBuffer)*Math.Min(sym.VolumeInUnitsMax,Math.Min(reference*risk/(perRisk+risk*entryCost),reference*.5/(marginUnit+.5*entryCost)))')
p.write_text(s)
print("Sizing reserve overlay applied; zero is legacy neutral; actual-risk check unchanged.")

# Optional causal daily-market handoff gate; generated only from closed D1 prices.
# The existing seed and core sizing/risk rules are untouched. Off preserves legacy behavior.
s=p.read_text()
once('double EntrySizingBuffer=0);','double EntrySizingBuffer=0,string HandoffGate="off");')
once('readonly Dictionary<int,SeedModule> modules=new();','readonly Dictionary<int,SeedModule> modules=new();readonly HashSet<int>? gateDays;int gateBlocks;')
once('string root=Environment.GetEnvironmentVariable("SEED_DATA")??throw new Exception("SEED_DATA_MISSING");','string root=Environment.GetEnvironmentVariable("SEED_DATA")??throw new Exception("SEED_DATA_MISSING");\n  if(c.HandoffGate!="off"){if(c.HandoffGate!="D1_504"&&c.HandoffGate!="D1_756")throw new Exception("INVALID_HANDOFF_GATE");gateDays=File.ReadAllLines(Path.Combine(root,"gate_"+c.HandoffGate+".txt")).Select(int.Parse).ToHashSet();if(gateDays.Count==0)throw new Exception("EMPTY_HANDOFF_GATE");}')
once('if(host.Account.Balance>=Goal&&host.Account.Equity>=Goal){graduated=at;graduationBalance=host.Account.Balance;return;}','if(host.Account.Balance>=Goal&&host.Account.Equity>=Goal){if(gateDays==null||gateDays.Contains(at.Year*10000+at.Month*100+at.Day)){graduated=at;graduationBalance=host.Account.Balance;return;}gateBlocks++;}')
once('Halted=halted,SeedMaxEquityDDPct=dd*100','Halted=halted,HandoffGate=c?.HandoffGate??"off",HandoffGateBlocks=gateBlocks,SeedMaxEquityDDPct=dd*100')
p.write_text(s)
print("Causal daily-regime handoff overlay applied; off is neutral.")
