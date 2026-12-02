#!/usr/bin/env python3
"""Retrospective XAU canonical native direction gate check on base source timestamps."""
import csv,json,hashlib,collections,datetime
from pathlib import Path
from cp33_frequency_gap import P,START,END,CASES,sha
from cp33_drawdown_diagnostic import small_array
source=P/'runs/fresh_xau_tape.json';feed=P/'native_inputs/xau_2012_2026.csv'
assert sha(source)=='be7347fa0faa699aac740e0dbfe46f798250bf1cf809a751fb0e1657e66e308e'
assert sha(feed)=='defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7'
rows=[x for x in json.loads(source.read_text())['Signals'] if START<=x['At']<END];keys={r['At'][:16].replace('T',' ')+':00+00:00':r for r in rows};assert len(keys)==len(rows)==1403
flags={}
with feed.open() as f:
 reader=csv.DictReader(f);assert reader.fieldnames==['timestamp','open','high','low','close','spread','roll','buy_ok','sell_ok']
 for r in reader:
  at=r['timestamp'];s=keys.get(at)
  if s is not None:
   assert at not in flags and r['buy_ok'] in ('0','1') and r['sell_ok'] in ('0','1') and s['Side'] in (-1,1)
   flags[s['At']]=r['buy_ok' if s['Side']==1 else 'sell_ok']=='1'
results=[]
for case,h in CASES.items():
 p=P/f'runs/CP33_CONTROL_{case}/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{case[-1]}.json.gz';assert sha(p)==h
 l=[x for x in small_array(p,'Ledger') if x['AcceptedChildren']>0 and x['Entry']<END and x['Exit']>=START];matched={x['Entry'] for x in l if x['Symbol']=='XAUUSD'}
 c=collections.Counter();groups=collections.defaultdict(collections.Counter)
 for s in rows:
  at=s['At'];flag='PASS' if flags.get(at) is True else 'FAIL' if flags.get(at) is False else 'NO_M1_ROW'
  opens=[x for x in l if x['Entry']<at<x['Exit']];ties=any(x['Entry']==at or x['Exit']==at for x in l)
  status='EXACT_ACCEPTED' if at in matched else 'OTHER_OR_SAME_ACTIVE' if opens or ties else 'NO_RECORDED_ACTIVE_BASKET'
  c[status,flag]+=1;groups[s['At'][:4],s['Side']][status,flag]+=1
 assert sum(c.values())==1403
 results.append({'case':case,'counts':[{'status':k[0],'direction_flag':k[1],'n':v} for k,v in sorted(c.items())],'by_year_side':[{'year':k[0],'side':k[1],'counts':[{'status':a[0],'direction_flag':a[1],'n':b} for a,b in sorted(v.items())]} for k,v in sorted(groups.items())]})
out={'classification':'Exact canonical input direction flags used by native Replay.cs Data.Load and XAU pre-PrepareBasket gate. Base tape not entire native merged tape; exact timestamp does not guarantee same side/family. Flag failure is one necessary gate for source direction, not causal P&L; flags may themselves require prospective provenance audit. No future returns used; not a recommendation to remove gate.','sources':{'feed_sha256':sha(feed),'base_tape_sha256':sha(source)},'source_rows':len(rows),'feed_match':len(flags),'results':results}
path=P/'xau_direction_flag_audit.json';path.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps([{k:v for k,v in r.items() if k!='by_year_side'} for r in results],indent=2));print('matched',len(flags),'output_sha',sha(path),'script_sha',sha(Path(__file__)))
