"""Apply to pinned native runtime after V8 patch and seed-buffer overlay.
Opt-in schedule from a separate causal shadow evaluator. Existing position
management remains active; new entries only when selected. Not LIVE code.
"""
from pathlib import Path
import sys
d=Path(sys.argv[1])
def once(p,a,b):
 s=p.read_text()
 assert s.count(a)==1,(str(p),a,s.count(a))
 p.write_text(s.replace(a,b))
(d/'native_replay/ExpertSchedule.cs').write_text("""using System.Globalization;
static class ExpertSchedule {
 static readonly string? file=Environment.GetEnvironmentVariable("RESEARCH_EXPERT_SCHEDULE");
 public static bool Enabled=>!string.IsNullOrWhiteSpace(file);
 static readonly Dictionary<int,int> map=new();
 static ExpertSchedule(){
  if(!Enabled)return;
  foreach(var line in File.ReadLines(file!)){
   var v=line.Split(',');if(v.Length!=2)throw new Exception("EXPERT_SCHEDULE_LAYOUT");
   int day=int.Parse(v[0],CultureInfo.InvariantCulture),mode=int.Parse(v[1],CultureInfo.InvariantCulture);
   if(mode< -1||mode>3||!map.TryAdd(day,mode))throw new Exception("EXPERT_SCHEDULE_VALUE");
  }
  if(map.Count==0)throw new Exception("EXPERT_SCHEDULE_EMPTY");
 }
 public static int Choice(DateTime at){
  if(!Enabled)return 3;
  if(!map.TryGetValue(at.Year*10000+at.Month*100+at.Day,out var v))throw new Exception("EXPERT_SCHEDULE_MISSING_DAY");
  return v;
 }
}
""")
p=d/'native_replay/SeedController.cs'
once(p,'readonly HashSet<long> recorded=new();','readonly HashSet<long> recorded=new();int researchHistoryCursor;')
once(p,'public bool Enabled=>c!=null;public bool GrowthEnabled=>c==null||graduated!=null&&!c.SeedOnly;','''public bool Enabled=>c!=null;public bool GrowthEnabled=>c==null||graduated!=null&&!c.SeedOnly;
 public bool GrowthAdmission(DateTime at)=>GrowthEnabled&&(!ExpertSchedule.Enabled||(!Active&&ExpertSchedule.Choice(at)==3));
 bool SeedAdmission(DateTime at)=>!GrowthEnabled&&graduated==null||ExpertSchedule.Enabled&&GrowthEnabled&&dd<.6&&ExpertSchedule.Choice(at)>=0&&ExpertSchedule.Choice(at)<3;''')
once(p,'if(c==null||GrowthEnabled)return;peak=', 'if(c==null||GrowthEnabled&&!ExpertSchedule.Enabled)return;peak=')
once(p,'if(c==null||graduated!=null)return;', 'if(c==null||graduated!=null&&!ExpertSchedule.Enabled)return;')
once(p,'foreach(var h in host.History.Where(h=>h.Label.StartsWith("RZSEED|")&&!recorded.Contains(h.PositionId)).ToArray()){','''while(researchHistoryCursor<host.History.Count){
   var h=host.History[researchHistoryCursor++];if(!h.Label.StartsWith("RZSEED|")||recorded.Contains(h.PositionId))continue;''')
once(p,'if(c==null||GrowthEnabled||graduated!=null||halted||Active||host.Positions.Count!=0','if(c==null||!SeedAdmission(at)||halted||Active||host.Positions.Count!=0')
once(p,'foreach(var p in signals){int sl=', 'foreach(var p in signals){if(ExpertSchedule.Enabled&&GrowthEnabled&&(p.Trend>>8)/100000-1!=ExpertSchedule.Choice(at))continue;int sl=')
p=d/'native_replay/Replay.cs'
s=p.read_text()
assert s.count('seed.GrowthEnabled&&EarlyAllows(')==2
s=s.replace('seed.GrowthEnabled&&EarlyAllows(','seed.GrowthAdmission(at)&&EarlyAllows(')
a='seed.Manage(host.Server.TimeInUtc);seed.Enter(at);if(seed.GrowthEnabled){addon.Manage(host.Server.TimeInUtc);if(legs.All(l=>l.Basket==null&&l.Acks.Count==0)&&host.Btc?.ResearchBatchQueued!=true)addon.Enter(at);}'
b='seed.Manage(host.Server.TimeInUtc);if(!ExpertSchedule.Enabled||!seed.GrowthEnabled||legs.All(l=>l.Basket==null&&l.Acks.Count==0)&&host.Btc?.ResearchBatchQueued!=true)seed.Enter(at);if(seed.GrowthEnabled){addon.Manage(host.Server.TimeInUtc);if(seed.GrowthAdmission(at)&&legs.All(l=>l.Basket==null&&l.Acks.Count==0)&&host.Btc?.ResearchBatchQueued!=true)addon.Enter(at);}'
assert s.count(a)==1
s=s.replace(a,b)
a='if(l.IsXau&&l.Basket!=null&&ResearchXau.IsAdded'
assert s.count(a)==1
s=s.replace(a,'if((!ExpertSchedule.Enabled||seed.GrowthAdmission(at))&&l.IsXau&&l.Basket!=null&&ResearchXau.IsAdded')
p.write_text(s)
print("RESEARCH_REVERSIBLE_ROUTER_PATCH_APPLIED")
