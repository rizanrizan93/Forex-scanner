"""Compare independent seed-only and CP93 growth shadow via past-only equity.
Rules fixed before seed-only native receipt. Research diagnostic; historical library.
"""
import bisect,gzip,json,math,hashlib,sys
from pathlib import Path
from datetime import datetime,timedelta,timezone
P=Path(__file__).resolve().parent; UTC=timezone.utc;START=datetime(2012,1,1,tzinfo=UTC);STOP=datetime(2020,12,31,tzinfo=UTC)
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00'))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p,seed):
 f=next(p.glob('*.json.gz'));d=json.load(gzip.open(f,'rt'));s=d['Summary'];assert int((p/'exit_code').read_text())==0 and s['ErrorCount']==0 and s['OpenPositions']==0 and not s['Quarantined'] and not d['CashFlows'];assert s['ActualCutoff']=='2020-12-31T21:59:00Z';assert abs(100+math.fsum(x['NetProfit'] for x in d['OrderLedger'])-s['EndingBalance'])<=max(1e-6,s['EndingBalance']*1e-10)
 mark=[(dt(x['At']),float(x['Equity'])) for x in d['EquityCurve']];settled=sorted(dt(x['Exit']) for x in d['Ledger'] if (x['Origin']=='SEED')==seed);assert all(math.isfinite(e) and e>0 for _,e in mark);assert all(a[0]<=b[0] for a,b in zip(mark,mark[1:]));return mark,settled,d['SeedAudit'],sha(f),s['EndingBalance']
def gate(sm,se,gm,ge,graduation,stop=STOP):
 st=[t for t,e in sm];sv=[e for t,e in sm];gt=[t for t,e in gm];gv=[e for t,e in gm];out=[];day=START
 def window(t,v,d):
  long=d-timedelta(days=365);short=d-timedelta(days=90);end=bisect.bisect_left(t,d);lo=bisect.bisect_right(t,long)-1;mi=bisect.bisect_right(t,short)-1
  if lo<0 or mi<lo or end<=mi:return None
  vals=v[lo:end];peak=vals[0];dd=0.
  for e in vals:peak=max(peak,e);dd=max(dd,1-e/peak)
  return math.log(v[end-1]/v[lo]),math.log(v[end-1]/v[mi]),dd
 while day<stop:
  long=day-timedelta(days=365)
  if long>=graduation and bisect.bisect_left(se,day)-bisect.bisect_left(se,long)>=15 and bisect.bisect_left(ge,day)-bisect.bisect_left(ge,long)>=15:
   a=window(st,sv,day);b=window(gt,gv,day)
   if a is not None and b is not None and b[0]>max(a[0],0) and b[1]>max(a[1],0) and b[2]<.60:out.append(int(day.strftime('%Y%m%d')))
  day+=timedelta(days=1)
 return out
if __name__=='__main__':
 sm,se,sa,sh,sb=load(P/'cp99_seed-only_2020_B1',True);gm,ge,ga,gh,gb=load(P/'cp97_shadow_physical2020_B1',False);assert not sa['GrowthEnabled'];graduation=dt(ga['GraduatedUtc']);a=gate(sm,se,gm,ge,graduation);tests=[]
 for year in (2016,2018,2020):
  cut=datetime(year,1,1,tzinfo=UTC);expected=[d for d in a if d<year*10000+101];assert gate([x for x in sm if x[0]<cut],[x for x in se if x<cut],[x for x in gm if x[0]<cut],[x for x in ge if x<cut],graduation,cut)==expected
  assert gate([(t,e*(20 if t>=cut else 1)) for t,e in sm],se,[(t,e*(.05 if t>=cut else 1)) for t,e in gm],ge,graduation,cut)==expected;tests.append({'year':year,'eligible_days':len(expected),'prefix_equal':True,'future_equity_shock_equal':True})
 out=P/'cp99_comparative_gate';out.mkdir();f=out/'gate_D1_756.txt';f.write_text(''.join(str(x)+'\n' for x in a));manifest={'classification':'comparative independent native shadow prefix, historical family pool; not full prospective','rule':'strict prior UTC marks; 365 and 90 day log growth both exceed seed-only and zero; >=15 settled baskets each over prior year, growth shadow sampled DD <60%; no future selection','seed_receipt':sh,'growth_receipt':gh,'seed_balance':sb,'growth_balance':gb,'first_eligible':a[0] if a else None,'eligible_days':len(a),'prefix_tests':tests,'gate_sha256':sha(f)};(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest,indent=2))
