"""Diagnostic causal eligibility gate from CP93 shadow-equity events.
The donor was historically selected; this is not independent OOS. Production
would need an actually concurrent shadow engine with point-in-time inputs.
Native filename D1_756 is an alias solely for the existing gate reader.
"""
from pathlib import Path
from datetime import datetime,timedelta,timezone
import argparse,bisect,math,json,gzip,hashlib
UTC=timezone.utc; START=datetime(2012,1,1,tzinfo=UTC); END=datetime(2026,11,14,tzinfo=UTC)
def parse(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def gate(marks,settlements,graduation,stop=END):
 ts=[t for t,e in marks]; es=[e for t,e in marks]; ex=sorted(settlements);assert all(a<=b for a,b in zip(ts,ts[1:])); assert all(math.isfinite(x) and x>0 for x in es)
 eligible=[]; day=START
 while day<stop:
  long=day-timedelta(days=365); short=day-timedelta(days=90)
  if long>=graduation:
   end=bisect.bisect_left(ts,day); lo=bisect.bisect_right(ts,long)-1; mid=bisect.bisect_right(ts,short)-1
   n=bisect.bisect_left(ex,day)-bisect.bisect_left(ex,long)
   if lo>=0 and mid>=lo and end>mid and n>=15:
    a,b,c=es[lo],es[mid],es[end-1];peak=a;dd=0.
    for e in es[lo:end]:peak=max(peak,e);dd=max(dd,1-e/peak)
    if c>a and c>b and dd<.60: eligible.append(int(day.strftime('%Y%m%d')))
  day+=timedelta(days=1)
 return eligible
def main():
 p=argparse.ArgumentParser();p.add_argument('receipt',type=Path);p.add_argument('out',type=Path);a=p.parse_args();d=json.load(gzip.open(a.receipt,'rt'));g=parse(d['SeedAudit']['GraduatedUtc']);marks=[(parse(r['At']),float(r['Equity'])) for r in d['EquityCurve']];settlements=[parse(r['Exit']) for r in d['Ledger'] if r['Origin']!='SEED'];del d
 full=gate(marks,settlements,g);assert full
 tests={}
 for year in (2016,2018,2021):
  cut=datetime(year,1,1,tzinfo=UTC);prefix=gate([(t,e) for t,e in marks if t<cut],[t for t in settlements if t<cut],g,cut);actual=[x for x in full if x<year*10000+101];assert prefix==actual
  perturbed=[(t,e if t<cut else e*20) for t,e in marks];shock=gate(perturbed,settlements,g,cut);assert shock==actual
  tests[str(year)]={'prefix_days':len(prefix),'prefix_equal':True,'future_equity_20x_equal_before_cut':True}
 a.out.mkdir();f=a.out/'gate_D1_756.txt';f.write_text(''.join(str(x)+'\n' for x in full));result={'classification':'past-only shadow evidence gate, historically selected shadow engine, not full prospective market test','shadow_receipt_sha256':sha(a.receipt),'rule':'strict prior UTC marks; at least 365 days after graduation; previous 365 and 90 day positive equity growth; 365-day maximum sampled drawdown <60%; >=15 settled growth baskets in previous year','first_eligible':full[0],'eligible_days':len(full),'gate_sha256':sha(f),'prefix_tests':tests,'limit':'Native filename D1_756 is a loader alias, not the archived D1_756 rule. Shadow replay must run independently in real time before production. No native candidate replay yet.'};(a.out/'manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
