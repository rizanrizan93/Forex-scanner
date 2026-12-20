"""Diagnostic only: bootstrap chronological weekly blocks of observed unitized
hourly equity marks. This does not re-execute, resize, or simulate broker liquidation.
No new strategy data, future signal use or trading authority.
"""
import argparse,datetime as dt,hashlib,json
from pathlib import Path
import numpy as np
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--trials',type=int,default=3000);a=p.parse_args()
def dtp(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def run(f):
 d=json.loads(f.read_text());r=d['result'];s=r['Summary'];initial=int(f.stem.split('-')[1]);cost=int(f.stem.split('-')[2][:-1]);flows=sorted(r['CashFlows'],key=lambda x:x['At'])
 birth,until=dtp(d['birth']),dtp(d['until']);marks=[(birth,float(initial))]
 units=1.;i=0
 for row in sorted(r['EquityCurve'],key=lambda x:x['At']):
  at=dtp(row['At'])
  while i<len(flows) and dtp(flows[i]['At'])<=at:
   fl=flows[i];nav=fl['EquityBefore']/units
   if nav<=0:raise ValueError('nonpositive NAV at contribution')
   marks.append((dtp(fl['At']),nav));units+=fl['Amount']/nav;i+=1
  marks.append((at,row['Equity']/units))
 while i<len(flows):
  fl=flows[i];nav=fl['EquityBefore']/units;marks.append((dtp(fl['At']),nav));units+=fl['Amount']/nav;i+=1
 marks.append((until,s['EndingEquity']/units))
 if any(v<=0 or not np.isfinite(v) for _,v in marks):return {'file':str(f),'status':'nonpositive_equity_not_bootstrappable'}
 # Preserve chronological within-week path, including carried opening NAV.
 weeks=[];cursor=0;prev=float(initial);start=birth
 while start<until:
  end=min(until,start+dt.timedelta(days=7));v=[prev]
  while cursor<len(marks) and (marks[cursor][0]<end or (end==until and marks[cursor][0]<=end)):
   v.append(marks[cursor][1]);cursor+=1
  v=np.asarray(v)/prev;peak=np.maximum.accumulate(v);weeks.append([v[-1],v.max(),v.min(),np.max(1-v/peak)]);prev*=v[-1];start=end
 w=np.asarray(weeks);rng=np.random.default_rng(20261220+birth.year*10+cost+initial)
 n=a.trials;eq=np.ones(n);peak=np.ones(n);dd=np.zeros(n)
 for _ in weeks:
  ix=rng.integers(len(w),size=n);b=w[ix];dd=np.maximum(dd,np.maximum(b[:,3],1-eq*b[:,2]/peak));peak=np.maximum(peak,eq*b[:,1]);eq*=b[:,0]
 return {'year':birth.year,'initial':initial,'cost':cost,'weeks':len(weeks),'hourly_and_funding_marks':len(marks),'trials':n,'p95_drawdown_pct':float(np.quantile(dd,.95)*100),'p50_drawdown_pct':float(np.quantile(dd,.5)*100),'p99_drawdown_pct':float(np.quantile(dd,.99)*100),'fraction_dd_over_60_pct':float((dd>.6).mean()*100),'raw_unitized_hourly_dd_pct':float(max(1-v/max(x[1] for x in marks[:i+1]) for i,(_,v) in enumerate(marks))*100) if len(marks)<3000 else float(np.max(1-np.array([x[1] for x in marks])/np.maximum.accumulate([x[1] for x in marks]))*100)}
files=[]
for year in range(2012,2027):
 folders=[a.root/'canonical-2026'] if year==2026 else [a.root/name/str(year) for name in ('rolling-matrix','rolling-extra','rolling-extra-2','rolling-grid')]
 complete=next((f for f in folders if len(list(f.glob('F3M106-*.json')))==4 and (f/'selector-evidence.json').exists()),None)
 if complete is not None:files.extend(sorted(complete.glob('F3M106-*.json')))
rows=[]
for f in files:
 try:rows.append(run(f))
 except (ValueError,KeyError,json.JSONDecodeError,ZeroDivisionError) as e:rows.append({'file':str(f),'status':'failed','reason':str(e)})
a.out.write_text(json.dumps({'classification':'NON_QUALIFYING_WEEKLY_EQUITY_BLOCK_BOOTSTRAP_DIAGNOSTIC','model':'Resample 7-calendar-day blocks of unitized hourly aggregate equity, preserving within-block observed path; no strategy rerun, no actual broker stop-out, no intrahour extrema; cannot establish live MC P95 compliance','rows':rows},indent=2,allow_nan=False)+'\n')
for r in rows:print(r)
