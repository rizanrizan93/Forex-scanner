"""Research-only performance patch. Apply to copied, already verified V8 source.
Requires append-only native ApiStubs History; parity must be proved before use.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'native_replay/XauAddonController.cs'
s=p.read_text()
old='readonly Dictionary<DateTime,List<SeedPoint>> tape=new();readonly HashSet<long> recorded=new();'
new=old+'int historyCursor;'
assert s.count(old)==1
s=s.replace(old,new,1)
old='foreach(var h in host.History.Where(h=>h.Label.StartsWith("RZADDON|")&&!recorded.Contains(h.PositionId)).ToArray()){'
new='''if(host.History.Count<historyCursor)throw new InvalidOperationException("ADDON_HISTORY_NOT_APPEND_ONLY");
  int historyEnd=host.History.Count;
  var newlyClosed=host.History.GetRange(historyCursor,historyEnd-historyCursor).Where(h=>h.Label.StartsWith("RZADDON|")&&!recorded.Contains(h.PositionId)).ToArray();
  historyCursor=historyEnd;
  foreach(var h in newlyClosed){'''
assert s.count(old)==1
p.write_text(s.replace(old,new,1))
print("ADDON_HISTORY_CURSOR_PATCH_APPLIED_RESEARCH_ONLY")
