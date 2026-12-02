#!/usr/bin/env python3
"""Recover archived direction gate inputs and reproduce flags at source-signal timestamps.
This is reproduction of a lagged archive, NOT point-in-time vintage certification.
"""
import collections,csv,hashlib,io,json,zipfile
from pathlib import Path
import numpy as np,pandas as pd
from pandas.tseries.offsets import CustomBusinessDay
from pandas.tseries.holiday import USFederalHolidayCalendar
from cp33_frequency_gap import P,START,END,sha
A=P/'input_archives'
raw=A/'RAW_XAU_EUR_REPLAY_EVIDENCE.zip';corrected=A/'RIZAN_XAU_REPLAY_2016_20261009_KOREKSI_UTC.zip';settlement=A/'RIZAN_REPLAY_SETTLEMENT_2016_2026_20261017.zip';nov=A/'RIZAN_NOVEMBER_REPLAY_AND_ENTRY_AUDIT_20261113.zip'
expected={raw:'f4f28c8f37a40dd7e6efe01f612dafd844a344858bf5845406e32bc9b90fb19c',corrected:'9a929b2ac3c5481a7cb9f96e9e17efa13a54917e07cfbe120ebad912d639456d',settlement:'8aede88d0be49ac8f134ad983d00ae67313fca35edd676f903b7d6b6016a3ecb',nov:'16664fc84da965b7a39a11056fd90eb707cf4b6cc16c2004cb3a48971636a56c'}
for p,h in expected.items():assert sha(p)==h,(p,sha(p))
source=P/'runs/fresh_xau_tape.json';feed=P/'native_inputs/xau_2012_2026.csv';assert sha(source)=='be7347fa0faa699aac740e0dbfe46f798250bf1cf809a751fb0e1657e66e308e' and sha(feed)=='defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7'
rows=[x for x in json.loads(source.read_text())['Signals'] if START<=x['At']<END];targets={x['At'][:16].replace('T',' ')+':00+00:00':x for x in rows};assert len(targets)==1403
actual={}
with feed.open() as f:
 for line in f:
  fields=line.rstrip('\r\n').split(',');at=fields[0]
  if at in targets:actual[at]=(int(fields[7]),int(fields[8]))
assert len(actual)==1400
# November_prepare maps the original uncorrected UTC-labelled row flags via
# searchsorted(original, corrected, side='right')-1; extension rows fail closed.
old_cut='2026-10-09 20:58:00+00:00'
q=sorted(k for k in actual if k<=old_cut);old={};i=0;prev=None
with zipfile.ZipFile(settlement) as z,io.TextIOWrapper(z.open('inputs/xau_2012_2026.csv')) as f:
 next(f)
 for line in f:
  fields=line.rstrip('\r\n').split(',');at=fields[0]
  while i<len(q) and q[i]<at:
   assert prev is not None;old[q[i]]=prev;i+=1
  prev=(at,int(fields[7]),int(fields[8]))
  if i==len(q):break
assert len(old)==len(q),(len(old),len(q))
assert all(actual[k]==v[1:] for k,v in old.items()),'November flag asof parity failed'
assert all(actual[k]==(0,0) for k in actual if k>old_cut),'extension not fail-closed'
with zipfile.ZipFile(raw) as z,zipfile.ZipFile(corrected) as c:
 oldcal=pd.read_csv(z.open('data/XAUUSD/data/events_2016_2025.csv'));newcal=pd.read_csv(c.open('calendar_2026.csv'));cal=pd.concat([oldcal,newcal]);macro=pd.read_csv(c.open('macro_daily.csv'),parse_dates=['observation_date']);member_hashes={'old_calendar':hashlib.sha256(z.read('data/XAUUSD/data/events_2016_2025.csv')).hexdigest(),'corrected_calendar':hashlib.sha256(c.read('calendar_2026.csv')).hexdigest(),'corrected_macro':hashlib.sha256(c.read('macro_daily.csv')).hexdigest()}
assert macro.observation_date.is_monotonic_increasing and not macro.observation_date.duplicated().any()
M=60_000_000_000;et=np.sort(pd.to_datetime(cal.timestamp_utc,utc=True,format='mixed').astype('int64').unique());bd=CustomBusinessDay(calendar=USFederalHolidayCalendar())
# Recompute both direction flags, not just the signal direction, at mapped old rows.
ats=sorted(old);ts=pd.DatetimeIndex(pd.to_datetime([old[k][0] for k in ats],utc=True)).asi8
j=np.searchsorted(et,ts-30*M);news=(j==len(et))|(et[np.minimum(j,len(et)-1)]>ts+495*M)
gates={};meta={}
for series,side,col in [('DFII10',1,'buy_ok'),('DGS10',-1,'sell_ok')]:
 v=macro[['observation_date',series]].dropna();av=pd.DatetimeIndex(v.observation_date.map(lambda x:x+2*bd)).tz_localize('America/New_York').tz_convert('UTC').asi8;de=v[series].diff().to_numpy();ix=np.searchsorted(av,ts,side='right')-1;k=np.maximum(ix,0)
 available=(ix>=0)&(ts-av[k]<=7*1440*M)&np.isfinite(de[k]);direction=side*de[k]<=0;gates[col]=available&direction&news;meta[col]=(available,direction)
 assert np.all(av[k][ix>=0]<=ts[ix>=0])
for i,at in enumerate(ats):
 assert (int(gates['buy_ok'][i]),int(gates['sell_ok'][i]))==old[at][1:],('flag generator mismatch',at,old[at],gates['buy_ok'][i],gates['sell_ok'][i])
counts=collections.Counter();by_side=collections.defaultdict(collections.Counter);outrows=[]
for i,at in enumerate(ats):
 s=targets[at];col='buy_ok' if s['Side']==1 else 'sell_ok';a,d=meta[col];reasons=[]
 if not a[i]:reasons.append('MISSING_OR_STALE_YIELD')
 elif not d[i]:reasons.append('YIELD_DIRECTION')
 if not news[i]:reasons.append('NEWS_WINDOW')
 tag='+'.join(reasons) if reasons else 'PASS';counts[tag]+=1;by_side[str(s['Side'])][tag]+=1;outrows.append({'signal_at':s['At'],'source_side':s['Side'],'original_flag_asof':old[at][0],'reason':tag})
for at,s in targets.items():
 if at not in actual:tag='NO_M1_ROW'
 elif at>old_cut:tag='EXTENSION_UNKNOWN_FAIL_CLOSED'
 else:continue
 counts[tag]+=1;by_side[str(s['Side'])][tag]+=1;outrows.append({'signal_at':s['At'],'source_side':s['Side'],'reason':tag})
assert sum(counts.values())==len(rows)
result={'classification':'Actual exact archived direction flag regeneration at 2020–2026 base source signal timestamps using recovered archived macro/calendar and November asof clock remap. Retrospective release lag/calendar, NOT true point-in-time macro or calendar vintage certification. No financial replay or parameter changes.','archives':{p.name:h for p,h in expected.items()},'input_member_hashes':member_hashes,'base_source_count':1403,'canonical_row_count':len(actual),'legacy_both_flag_pairs_exact':len(old),'extension_both_zero':len(actual)-len(old),'missing_row_count':len(rows)-len(actual),'original_last_corrected':old_cut,'direction_reason_counts':dict(counts),'by_side':{k:dict(v) for k,v in sorted(by_side.items())},'rows':outrows}
p=P/'xau_macro_provenance_actual.json';p.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2));print('output_sha256',sha(p),'script_sha256',sha(Path(__file__)))
