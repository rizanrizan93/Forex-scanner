"""Replay-only history scan optimization. Preserve the snapshot boundary, insertion
order, deduplication, closure callback and cooldown arithmetic exactly.
Native History is an append-only List<HistoricalTrade> in the verified stub.
No strategy parameters or admission rules are changed.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])/'native_replay'
for name,label in [('SeedController.cs','RZSEED|'),('XauAddonController.cs','RZADDON|')]:
    p=root/name;s=p.read_text()
    a='readonly HashSet<long> recorded=new();'
    assert s.count(a)==1,(name,'FIELD',s.count(a))
    s=s.replace(a,a+'int cp56HistoryCursor;')
    a='foreach(var h in host.History.Where(h=>h.Label.StartsWith("'+label+'")&&!recorded.Contains(h.PositionId)).ToArray()){'
    b='''int cp56HistoryEnd=host.History.Count;
  if(cp56HistoryEnd<cp56HistoryCursor)throw new InvalidOperationException("CP56_HISTORY_SHRANK");
  while(cp56HistoryCursor<cp56HistoryEnd){
   var h=host.History[cp56HistoryCursor++];
   if(!h.Label.StartsWith("'''+label+'''")||recorded.Contains(h.PositionId))continue;'''
    assert s.count(a)==1,(name,'SCAN',s.count(a))
    p.write_text(s.replace(a,b))
print("CP56_APPEND_ONLY_HISTORY_CURSOR_APPLIED")
