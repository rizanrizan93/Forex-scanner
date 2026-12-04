"""CP07 shared-wallet idle fallback, research only. No ownership or risk bypass."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/'native_replay'
p=root/'SeedController.cs';s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP07_ANCHOR',a,s.count(a))
 s=s.replace(a,b)
edit(' DateTime deadline,nextEntry,day;', ''' internal static bool CP07Fallback=>Environment.GetEnvironmentVariable("RESEARCH_V7_CP07_IDLE_FALLBACK")=="1";
 int cp07FallbackEntries;
 DateTime deadline,nextEntry,day;''')
edit('c=SeedSettings.Current;if(c==null)return;', '''c=SeedSettings.Current;if(CP07Fallback&&(c==null||c.SeedOnly||!V5ReplayGate.Enabled||!V5ReplayGate.GrowthEnabled))throw new Exception("CP07_FALLBACK_SCOPE");if(c==null)return;''')
edit('public void Observe(){if(c==null||GrowthEnabled)return;', 'public void Observe(){if(c==null||GrowthEnabled&&!CP07Fallback)return;')
edit('public void Manage(DateTime at){if(c==null||graduated!=null)return;', 'public void Manage(DateTime at){if(c==null||graduated!=null&&!CP07Fallback)return;')
edit('if(c==null||GrowthEnabled||graduated!=null||halted||Active||host.Positions.Count!=0||at<nextEntry||', 'if(c==null||(!CP07Fallback&&(GrowthEnabled||graduated!=null))||halted||Active||host.Positions.Count!=0||at<nextEntry||')
edit('var pos=result.Position;entries++;','var pos=result.Position;entries++;if(CP07Fallback&&graduated!=null)cp07FallbackEntries++;')
edit('Entries=entries,Requests=requests,','Entries=entries,CP07Fallback=CP07Fallback,CP07FallbackEntries=cp07FallbackEntries,Requests=requests,')
p.write_text(s)
p=root/'Replay.cs';s=p.read_text()
edit('seed.Manage(host.Server.TimeInUtc);seed.Enter(at);','''seed.Manage(host.Server.TimeInUtc);
   if(!SeedController.CP07Fallback||(legs.All(l=>!l.Active)&&host.Btc?.ResearchBatchQueued!=true&&host.Positions.Count==0&&host.PendingOrders.Count==0))seed.Enter(at);''')
p.write_text(s)
print("CP07_IDLE_FALLBACK_APPLIED_DEFAULT_OFF")
