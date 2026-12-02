"""Observed CP17 ledger activity; lower bound on open/close events, not client request rate or broker capacity certification."""
import collections,datetime as dt,gzip,json,glob,sys,hashlib
from pathlib import Path
out={}
for p in sorted(glob.glob(sys.argv[1])):
 j=json.load(gzip.open(p,'rt'));ev=[];sy=collections.defaultdict(list)
 for r in j['OrderLedger']:
  a=dt.datetime.fromisoformat(r['EntryTime'].replace('Z','+00:00')).timestamp();b=dt.datetime.fromisoformat(r['ClosingTime'].replace('Z','+00:00')).timestamp();ev.extend((a,b));sy[r['SymbolName']].append(r['VolumeInUnits'])
 ev.sort();peak={}
 for width in [1,60,3600,86400]:
  l=0;best=0;at=0
  for i,t in enumerate(ev):
   while ev[l]<=t-width:l+=1
   if i-l+1>best:best=i-l+1;at=t
  peak[str(width)]={'observed_open_close_events':best,'window_end_utc':dt.datetime.fromtimestamp(at,dt.timezone.utc).isoformat()}
 out[Path(p).parent.name]={'sha256':hashlib.file_digest(open(p,'rb'),'sha256').hexdigest(),'physical_fill_count':len(j['OrderLedger']),'observed_activity_count':len(ev),'activity_peaks':peak,'maximum_filled_units':{k:max(v) for k,v in sy.items()},'maximum_gross_notional':j['Diagnostics']['MaximumGrossEntryNotionalUSD'],'maximum_concurrent_positions':j['Diagnostics']['MaximumSimultaneousPositions'],'stopout_model':j['Diagnostics']['StopOutPolicyImplemented']}
Path(sys.argv[2]).write_text(json.dumps(out,indent=2)+'\n')
