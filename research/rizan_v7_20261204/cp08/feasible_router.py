"""CP08 research-only candidate rank and definite-no-fill fallback.
Native SeedController owns actual equity sizing, protective stops and postfill validation.
Do not change any risk/margin thresholds. Use only SeedOnly physical Phase-A runs.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/SeedController.cs';s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP08_ROUTER_ANCHOR',a[:160],s.count(a))
 s=s.replace(a,b)
edit(' DateTime deadline,nextEntry,day;', ''' readonly bool cp08Router=Environment.GetEnvironmentVariable("RESEARCH_V7_CP08_FEASIBLE_ROUTER")=="1";
 long cp08Candidates,cp08DefiniteRejects,cp08AlternativeFills;
 DateTime deadline,nextEntry,day;''')
edit('c=SeedSettings.Current;if(c==null)return;', '''c=SeedSettings.Current;
 if(cp08Router&&(c==null||!c.SeedOnly||c.Modules==null||!V5ReplayGate.Enabled||!V5ReplayGate.GrowthEnabled||Environment.GetEnvironmentVariable("RESEARCH_CP33_EMPTY_BTC_PREFIX")!="1"))throw new Exception("CP08_ROUTER_SCOPE");
 if(c==null)return;''')
edit('foreach(var p in signals){int sl=', '''foreach(var p in (cp08Router?signals.OrderBy(z=>(z.Trend>>8)/10000).ThenBy(z=>z.Symbol).ThenBy(z=>z.Trend).ToList():signals)){if(cp08Router)cp08Candidates++;int sl=''')
edit('count++;if(!result.IsSuccessful||result.Position==null){nextEntry=host.Server.TimeInUtc.AddMinutes(5);return;}', '''count++;if(!result.IsSuccessful||result.Position==null){
    if(cp08Router&&!result.IsSuccessful&&result.Position==null&&result.Error=="V5_ADMISSION_DENIED"&&count<Days[c.Day]){cp08DefiniteRejects++;continue;}
    nextEntry=host.Server.TimeInUtc.AddMinutes(5);return;
   }''')
edit('var pos=result.Position;entries++;','var pos=result.Position;entries++;if(cp08Router&&(p.Trend>>8)/10000>1)cp08AlternativeFills++;')
edit('Entries=entries,Requests=requests,','Entries=entries,CP08Router=cp08Router,CP08Candidates=cp08Candidates,CP08DefiniteRejects=cp08DefiniteRejects,CP08AlternativeFills=cp08AlternativeFills,Requests=requests,')
p.write_text(s)
print("CP08_FEASIBLE_ROUTER_APPLIED_DEFAULT_OFF")
