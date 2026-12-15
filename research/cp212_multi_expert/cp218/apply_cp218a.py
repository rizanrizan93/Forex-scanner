#!/usr/bin/env python3
"""CP218A: bounded experiment, native settled seed health/affordability gates early growth.
Not independent expert arbitration. Apply to exact frozen CP214A source only."""
import sys,pathlib
root=pathlib.Path(sys.argv[1])/"native_replay"
def edit(n,a,b):
 p=root/n;s=p.read_text()
 if s.count(a)!=1:raise ValueError((n,a,s.count(a)))
 p.write_text(s.replace(a,b))
p=root/"Cp218Gate.cs"
assert not p.exists()
p.write_text('''// Research-only controller. No calendar/year-based route.
static class Cp218Gate {
 public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CP218_SEED_HEALTH")=="1";
 public static bool Graduated;
 static readonly List<(DateTime At,double R)> seed=new();
 static readonly List<DateTime> rejects=new();
 static readonly Dictionary<string,int> counts=new();
 public static void Reset(){seed.Clear();rejects.Clear();counts.Clear();Graduated=false;}
 static void Count(string k){counts[k]=counts.GetValueOrDefault(k)+1;}
 public static void Record(Trade t){
  if(!Enabled||t.Origin!="SEED")return;
  // Seed has exclusive single-position ownership; no extra contributions.
  double before=t.BalanceAfter-t.Pnl;
  if(!double.IsFinite(before)||before<=0||!double.IsFinite(t.Pnl)||t.Pnl<=-before)throw new Exception("CP218_INVALID_NATIVE_SEED_RETURN");
  seed.Add((t.Exit,Math.Log(1+t.Pnl/before)));
 }
 public static void Reject(DateTime t){if(Enabled)rejects.Add(t);}
 static string State(DateTime at){
  var h=seed.Where(x=>x.At<at&&x.At>=at.AddDays(-90)).OrderBy(x=>x.At).TakeLast(32).ToArray();
  if(h.Length>=12){
   double m=h.Average(x=>x.R),se=Math.Sqrt(h.Sum(x=>(x.R-m)*(x.R-m))/(h.Length-1)/h.Length);
   if(m+se<0)return "negative";
   if(m-se>0)return "healthy";
  }
  int n=rejects.Count(t=>t<at&&t>=at.AddDays(-30));
  if(n>=12&&!seed.Any(x=>x.At<at&&x.At>=at.AddDays(-14)))return "unaffordable";
  return "unknown";
 }
 public static bool Early(DateTime at){if(!Enabled)return true;string state=State(at);Count(state);return state=="negative"||state=="unaffordable";}
 public static object Audit()=>new{Enabled,SettledSeed=seed.Count,MinimumLotRejects=rejects.Count,Decisions=counts};
 public static void SelfTest(){
  var t=DateTime.UnixEpoch.AddDays(10000);
  void Eq(string expected){if(State(t)!=expected)throw new Exception("CP218_STATE_"+expected);}
  Reset();Eq("unknown");
  for(int i=1;i<=12;i++)seed.Add((t.AddDays(-i),.04));Eq("healthy");
  Reset();for(int i=1;i<=12;i++)seed.Add((t.AddDays(-i),-.04));Eq("negative");
  Reset();for(int i=1;i<=11;i++)seed.Add((t.AddDays(-i),-.04));seed.Add((t,-1));seed.Add((t.AddDays(1),-1));Eq("unknown");
  Reset();for(int i=1;i<=12;i++)rejects.Add(t.AddDays(-i));Eq("unaffordable");
  seed.Add((t.AddDays(-1),.05));Eq("unknown");
  Reset();for(int i=1;i<=12;i++)rejects.Add(t.AddDays(-i-40));Eq("unknown");
  Reset();Console.WriteLine("CP218 PASS 7 causal seed-health fixtures");
 }
}
''')
edit("Replay.cs",'if(args.Length==1&&args[0]=="--cp214-selftest")','if(args.Length==1&&args[0]=="--cp218-selftest"){Cp218Gate.SelfTest();return;}\nif(args.Length==1&&args[0]=="--cp214-selftest")')
edit("Replay.cs",'var engine=new Simulation(scenario,','Cp218Gate.Reset();if(Cp218Gate.Enabled&&(!AdaptiveGrowthBrain.CP214Enabled||profile.Seed==null))throw new Exception("CP218_REQUIRES_CP214_AND_SEED");\n var engine=new Simulation(scenario,')
edit("Replay.cs",'void RecordV5(Trade t){trades.Add(t);','void RecordV5(Trade t){Cp218Gate.Record(t);trades.Add(t);')
# Set graduation mode for DonorAllow on the current bar only after native CAAE update.
edit("Replay.cs",'if((seed.GrowthEnabled||(AdaptiveGrowthBrain.CP214Enabled&&hasSignal&&CP214Idle())','Cp218Gate.Graduated=seed.GrowthEnabled;\n    if((seed.GrowthEnabled||(AdaptiveGrowthBrain.CP214Enabled&&hasSignal&&CP214Idle()&&Cp218Gate.Early(at))')
edit("Replay.cs",'&&EarlyAllows(l.Symbol)&&l.Basket==null&&hasSignal','&&(EarlyAllows(l.Symbol)||(Cp218Gate.Enabled&&!seed.GrowthEnabled))&&l.Basket==null&&hasSignal')
edit("Replay.cs",'if(AdaptiveGrowthBrain.CP214Enabled&&!seed.GrowthEnabled&&CP214Idle()&&EarlyAllows("BTCUSD")','Cp218Gate.Graduated=seed.GrowthEnabled;\n   if(AdaptiveGrowthBrain.CP214Enabled&&!seed.GrowthEnabled&&CP214Idle()&&Cp218Gate.Early(at)&&(EarlyAllows("BTCUSD")||Cp218Gate.Enabled)')
edit("Replay.cs",'CP214Audit=AdaptiveGrowthBrain.CP214Audit(),SeedAudit=','CP214Audit=AdaptiveGrowthBrain.CP214Audit(),CP218Audit=Cp218Gate.Audit(),SeedAudit=')
edit("SeedController.cs",'if(units<sym.VolumeInUnitsMin){unaffordable++;continue;}','if(units<sym.VolumeInUnitsMin){unaffordable++;Cp218Gate.Reject(at);continue;}')
edit("AdaptiveGrowthBrain.cs",'if(CP214Enabled)return CP214Permit(symbol,at,side,donor);','if(Cp218Gate.Enabled&&(donor=="S"||Cp218Gate.Graduated))return true;\n  if(CP214Enabled)return CP214Permit(symbol,at,side,donor);')
print("CP218A exact source anchors applied")
