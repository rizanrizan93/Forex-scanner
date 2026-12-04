"""Wire immutable native-exported, strictly matured daily evidence into Seed graduation.
Ordinary GrowthBrain risk scaling is unchanged and must be disabled in this experiment.
"""
from pathlib import Path
import shutil,sys
d=Path(sys.argv[1])/'native_replay';src=Path(__file__).resolve().parent
for n in ('CausalPhaseCapital.cs','V6PhaseGate.cs'):
 assert not (d/n).exists(),n
 shutil.copy2(src/n,d/n)
def edit(p,a,b):
 s=p.read_text();assert s.count(a)==1,(p.name,a,s.count(a));p.write_text(s.replace(a,b))
p=d/'V6PhaseGate.cs'
edit(p,'using System.Collections.Generic;', '''using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using System.Globalization;
using System.Security.Cryptography;''')
edit(p,' public static void Reset(){', ''' sealed record Evidence(DateTime Day,string Symbol,int Regime,double Novelty,int Count,DateTime LastClosed,double Short,double Long,bool Decay);
 static readonly Dictionary<DateTime,List<Evidence>> daily=new();
 static string? evidenceHash;
 static DateTime Parse(string s)=>DateTime.Parse(s,CultureInfo.InvariantCulture,DateTimeStyles.AssumeUniversal|DateTimeStyles.AdjustToUniversal);
 public static void Load(){
  Reset();daily.Clear();evidenceHash=null;
  if(!Enabled)return;
  if(Environment.GetEnvironmentVariable("RESEARCH_GROWTH_BRAIN")=="1"||Environment.GetEnvironmentVariable("RESEARCH_GROWTH_BRAIN_EXPORT_ONLY")=="1")throw new InvalidOperationException("V6_PHASE_MUST_ISOLATE_GROWTH_SCALING");
  var path=Environment.GetEnvironmentVariable("RESEARCH_V6_EVIDENCE_FILE")??throw new InvalidOperationException("V6_EVIDENCE_REQUIRED");
  var expected=Environment.GetEnvironmentVariable("RESEARCH_V6_EVIDENCE_SHA256")??throw new InvalidOperationException("V6_EVIDENCE_HASH_REQUIRED");
  byte[] bytes=File.ReadAllBytes(path);evidenceHash=Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
  if(!string.Equals(expected,evidenceHash,StringComparison.Ordinal))throw new InvalidOperationException("V6_EVIDENCE_HASH_MISMATCH");
  using var json=JsonDocument.Parse(bytes);var seen=new HashSet<(DateTime,string)>();int mature=0;
  foreach(var q in json.RootElement.EnumerateArray()){
   var d=Parse(q.GetProperty("Day").GetString()!);var symbol=q.GetProperty("Symbol").GetString()!;
   var e=new Evidence(d,symbol,q.GetProperty("Regime").GetInt32(),q.GetProperty("Novelty").GetDouble(),q.GetProperty("Count").GetInt32(),Parse(q.GetProperty("LastClosed").GetString()!),q.GetProperty("Short").GetDouble(),q.GetProperty("Long").GetDouble(),q.GetProperty("Decay").GetBoolean());
   if(d!=d.Date||symbol is not ("EURUSD" or "XAUUSD" or "BTCUSD")||!seen.Add((d,symbol))||e.Count<0||!double.IsFinite(e.Novelty)||!double.IsFinite(e.Long)||!double.IsFinite(e.Short)||e.LastClosed>=d)throw new InvalidOperationException("V6_INVALID_OR_FUTURE_EVIDENCE");
   if(e.Count>0){if(e.LastClosed==DateTime.MinValue)throw new InvalidOperationException("V6_MISSING_CLOSED_TIME");mature++;}
   else if(e.LastClosed!=DateTime.MinValue)throw new InvalidOperationException("V6_EMPTY_EVIDENCE_WITH_CLOSE");
   if(!daily.TryGetValue(d,out var list))daily[d]=list=new();list.Add(e);
  }
  if(mature==0||daily.Count==0)throw new InvalidOperationException("V6_PHASE_EVIDENCE_NOT_BUILT");
  foreach(var kv in daily)if(kv.Value.Count!=3)throw new InvalidOperationException("V6_DAILY_EVIDENCE_INCOMPLETE");
  Console.WriteLine("V6_PHASE_EXTERNAL_EVIDENCE_READY days="+daily.Count+" rows="+seen.Count+" mature="+mature+" sha256="+evidenceHash);
 }
 static (bool Ready,DateTime LastClosed) Readiness(DateTime at){
  if(!daily.TryGetValue(at.Date,out var rows))throw new InvalidOperationException("V6_DAILY_EVIDENCE_MISSING");
  var newest=DateTime.MinValue;
  foreach(var q in rows)
   if(q.Count>=32&&q.Long>.05&&q.Short>=0&&!q.Decay&&q.Regime!=3&&q.Novelty<4&&q.LastClosed<at.Date&&q.LastClosed>=at.Date.AddDays(-30)&&q.LastClosed>newest)newest=q.LastClosed;
  return (newest!=DateTime.MinValue,newest);
 }
 public static void Reset(){''')
edit(p,'var ready=AdaptiveGrowthBrain.V6Readiness(at);','var ready=Readiness(at);')
edit(p,'new{Enabled,Observations=observations}','new{Enabled,EvidenceHash=evidenceHash,EvidenceDays=daily.Count,Observations=observations}')
p=d/'SeedController.cs'
edit(p,'if(c.HandoffGate!="off"){','if(c.HandoffGate!="off"&&!V6PhaseGate.Enabled){')
edit(p,'if(gateDays==null||gateDays.Contains(at.Year*10000+at.Month*100+at.Day)){graduated=at;',
'if(V6PhaseGate.Enabled?V6PhaseGate.Allow(at,host.Account.Balance,host.Account.Equity,peak,host.Positions.Count,host.PendingOrders.Count,host.PortfolioReady&&host.NoForeignExposure(),Goal):(gateDays==null||gateDays.Contains(at.Year*10000+at.Month*100+at.Day))){graduated=at;')
edit(p,'HandoffGate=c?.HandoffGate??"off",','HandoffGate=V6PhaseGate.Enabled?"V6_MATURE_READINESS_EXTERNAL":c?.HandoffGate??"off",')
p=d/'Replay.cs'
edit(p,'var engine=new Simulation(scenario,','V6PhaseGate.Load();\n var engine=new Simulation(scenario,')
edit(p,'AdaptiveGrowthBrain.Finish();if(V5ReplayGate.Enabled)','AdaptiveGrowthBrain.Finish();if(V6PhaseGate.Enabled)File.WriteAllText(args[2]+".v6_phase.json",JsonSerializer.Serialize(V6PhaseGate.Audit()));if(V5ReplayGate.Enabled)')
edit(p,'if(args.Length==1&&args[0]=="--cp51-selftest")','if(args.Length==1&&args[0]=="--v6-phase-selftest"){V6PhaseGate.SelfTest();return;}\n  if(args.Length==1&&args[0]=="--cp51-selftest")')
print("V6_PHASE_EXTERNAL_EVIDENCE_WIRED")
