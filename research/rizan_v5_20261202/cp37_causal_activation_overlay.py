"""CP37B causal growth activation. No pre-handoff recovered scheduler events."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(p,a,b):
 s=p.read_text()
 if s.count(a)!=1:raise ValueError(("CP37_ACTIVATION_ANCHOR",p.name,a[:160],s.count(a)))
 p.write_text(s.replace(a,b))
p=root/'native_replay/ResearchBtc.cs'
edit(p,''' public static Dictionary<DateTime,BtcSignal> CP37Merge(Dictionary<DateTime,BtcSignal> primary){
  if(!CP34BExecution.FullRecovered)return primary;
  int added=0,collision=0;
  foreach(var pair in cp37Recovered)if(primary.TryAdd(pair.Key,pair.Value))added++;else collision++;
  Console.WriteLine($"CP37_LATE_MERGE added={added} collision={collision}");
  return primary;
 }''',''' public static void CP37Activate(Dictionary<DateTime,BtcSignal> primary,DateTime current,DateTime cutoff){
  if(!CP34BExecution.FullRecovered||current>=cutoff)throw new ArgumentException("CP37_ACTIVATION_SCOPE");
  int added=0,collision=0,skipped=0;
  foreach(var pair in cp37Recovered){
   if(pair.Key<current||pair.Key>=cutoff){skipped++;continue;}
   if(primary.TryAdd(pair.Key,pair.Value))added++;else collision++;
  }
  Console.WriteLine($"CP37_CAUSAL_ACTIVATION at={current:O} added={added} collision={collision} skipped={skipped}");
 }''')
p=root/'native_replay/Replay.cs'
edit(p,'\n selectedBtc=ResearchBtc.CP37Merge(selectedBtc);','')
edit(p,'public object Run(){','public object Run(){\n  bool cp37Waiting=CP34BExecution.FullRecovered;')
edit(p,'if(at>=cutoff)break;','''if(at>=cutoff)break;
   // Activation is derived only from already observed seed graduation. No
   // recovered timestamps are allowed into the scheduler before handoff.
   if(cp37Waiting&&seed.GrowthEnabled){
    cp37Waiting=false;ResearchBtc.CP37Activate(bt,at,cutoff);
    signals=signals.Where(t=>t>=at).Concat(bt.Keys.Where(t=>t>=at&&t<cutoff)).Distinct().OrderBy(t=>t).ToArray();si=0;
   }''')
print("CP37_CAUSAL_HANDOFF_ACTIVATION_PATCH_APPLIED")
