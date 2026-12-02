"""Archive diagnostics only. Optimistic grouping uses hindsight and is NOT an execution replay."""
import zipfile,gzip,json,collections,math,sys
from pathlib import Path
out={}
with zipfile.ZipFile(sys.argv[1]) as z:
 for c in [1,2]:
  with z.open(f'runs/integrated_adaptive_b{c}/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{c}.json.gz') as f,gzip.GzipFile(fileobj=f) as g:j=json.load(g)
  rows=j['OrderLedger'];same=collections.defaultdict(float);optimistic=collections.defaultdict(lambda:[None,None,0.])
  maxvol={'XAUUSD':2000,'EURUSD':2000000,'BTCUSD':100}
  for r in rows:
   sym=r['SymbolName'];v=r['VolumeInUnits'];key=(sym,r['Side'],r['EntryTime'],r['ClosingTime'],r['EntryPrice'],r['ExitPrice']);same[key]+=v
   k=(sym,r['Side'],'|'.join(r['Label'].split('|')[:2]));a=optimistic[k];a[0]=min(a[0] or r['EntryTime'],r['EntryTime']);a[1]=max(a[1] or r['ClosingTime'],r['ClosingTime']);a[2]+=v
  capcount=lambda d:sum(math.ceil(v/maxvol[k[0]]-1e-12) for k,v in d.items())
  events=collections.Counter()
  for k,(a,b,v) in optimistic.items():
   n=math.ceil(v/maxvol[k[0]]-1e-12);events[a]+=n;events[b]-=n
  cum=peak=0
  for k,v in sorted(events.items()):cum+=v;peak=max(peak,cum)
  out[str(c)]={'orders':len(rows),'same_fill_exit_groups':len(same),'same_fill_exit_capped_orders':capcount(same),'optimistic_signal_groups':len(optimistic),'optimistic_signal_capped_orders':sum(math.ceil(a[2]/maxvol[k[0]]-1e-12) for k,a in optimistic.items()),'optimistic_signal_all_volume_interval_peak':peak,'max_units_per_order_stub':maxvol}
  del j,rows,same,optimistic
Path(sys.argv[2]).write_text(json.dumps(out,indent=2)+'\n')
