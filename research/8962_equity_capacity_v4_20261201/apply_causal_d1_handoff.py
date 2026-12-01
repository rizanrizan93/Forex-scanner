"""Opt-in replacement for precomputed D1_756 handoff file, built from restored M1.
No admission-vector substitution. Default retains the frozen file path.
"""
from pathlib import Path
import shutil,sys
d=Path(sys.argv[1]);p=d/'native_replay'
shutil.copy2(Path(__file__).resolve().parent/'HandoffGate'/'D1HandoffGate.cs',p/'D1HandoffGate.cs')
def once(path,old,new):
 s=path.read_text()
 if s.count(old)!=1:raise RuntimeError((path,old,s.count(old)))
 path.write_text(s.replace(old,new))
q=p/'SeedController.cs'
once(q,'public static SeedConfig? Current;public static int LastYear;','public static SeedConfig? Current;public static int LastYear;public static HashSet<int>? CausalHandoffDays;')
once(q,'gateDays=File.ReadAllLines(Path.Combine(root,"gate_"+c.HandoffGate+".txt")).Select(int.Parse).ToHashSet();','gateDays=SeedSettings.CausalHandoffDays??File.ReadAllLines(Path.Combine(root,"gate_"+c.HandoffGate+".txt")).Select(int.Parse).ToHashSet();')
q=p/'Replay.cs'
old='SeedSettings.Current=profile.Seed;SeedSettings.LastYear=profile.EndYear??profile.Year;'
new=old+'''
 SeedSettings.CausalHandoffDays=null;
 if(Environment.GetEnvironmentVariable("RESEARCH_CAUSAL_D1_HANDOFF")=="1"&&profile.Seed!=null&&profile.Seed.HandoffGate!="off"){
    int look=profile.Seed.HandoffGate=="D1_756"?756:profile.Seed.HandoffGate=="D1_504"?504:throw new Exception("UNKNOWN_D1_HANDOFF");
    var g=new Rizan.Research.V3.D1HandoffGate(look);var permitted=new HashSet<int>();
    DateTime? day=null;double hi=0,close=0;
    void CloseDay(){
       if(day==null)return;
       var b=new Rizan.Research.V3.DailyGateBar(DateTime.SpecifyKind(day.Value,DateTimeKind.Utc),hi,close);
       var mark=g.Observe(b,b.DayUtc.AddDays(1));var t=mark.AvailableUtc;
       if(mark.Allowed)permitted.Add(t.Year*10000+t.Month*100+t.Day);
    }
    foreach(var r in xdata.Rows){
       if(day!=r.At.Date){CloseDay();day=r.At.Date;hi=r.High;}
       else hi=Math.Max(hi,r.High);
       close=r.Close;
    }
    CloseDay();
    if(Environment.GetEnvironmentVariable("RESEARCH_VERIFY_D1_HANDOFF")=="1"){
       var expected=File.ReadAllLines(Path.Combine(Environment.GetEnvironmentVariable("SEED_DATA")!,"gate_"+profile.Seed.HandoffGate+".txt")).Select(int.Parse).ToHashSet();
       if(!expected.SetEquals(permitted))throw new Exception("D1_HANDOFF_PARITY_FAILED");
       Console.WriteLine("CAUSAL_D1_HANDOFF_EXACT_PARITY="+permitted.Count);
    }
    SeedSettings.CausalHandoffDays=permitted;
 }
'''
once(q,old,new)
print("CAUSAL_D1_HANDOFF_PORT_APPLIED; historical seed admission tape still required")
