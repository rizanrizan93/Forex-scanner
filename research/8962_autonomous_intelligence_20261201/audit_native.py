"""Audit completed native receipts only; sampled-equity moving-block bootstrap."""
from pathlib import Path
import numpy as np,gzip,json,hashlib,math,sys,collections
D=Path(__file__).resolve().parent
paths=[Path(x) for x in sys.argv[1:]] or list(D.glob('brain_runs/*/*.json.gz'))+list(D.glob('runs/full_B2/*.json.gz'))
results=[]
for p in sorted(paths):
 with gzip.open(p,'rt') as f:r=json.load(f)
 s=r['Summary'];cfg=s['cfg'];year=cfg['LastYear'];assert s['ActualCutoff']==('2026-11-13T03:00:00Z' if year==2026 else f'{year}-12-31T21:59:00Z'),s['ActualCutoff'];assert s['TotalContributions']==100 and not r['CashFlows'] and not r['Open'] and s['ErrorCount']==0 and not r['Errors'] and not s['Quarantined'] and not s['AccountingBlock'] and s['ClockMonotonic'] and len(r['OrderLedger'])==s['Orders'] and len(r['Ledger'])==s['Baskets'];res=100+math.fsum(t['NetProfit'] for t in r['OrderLedger'])-s['EndingBalance'];assert abs(res)<max(.001,s['EndingBalance']*1e-10)
 e=np.asarray([x['Equity'] for x in r['EquityCurve']]);assert np.all(e>0);v=np.diff(np.log(e));n=len(v);rng=np.random.default_rng(20261201);dd=[]
 for j in range(40):
  i=(rng.integers(0,max(1,n-24+1),size=(100,(n+23)//24))[:,:,None]+np.arange(24)).reshape(100,-1)[:,:n];x=np.cumsum(v[i],axis=1);pk=np.maximum.accumulate(np.maximum(x,0),axis=1);dd.extend((1-np.exp(x-pk)).max(1))
 a=p.parent/'growth_brain_admissions.json';ad=json.load(open(a)) if a.exists() else []
 out=dict(case=p.parent.name,receipt_sha256=hashlib.file_digest(p.open('rb'),'sha256').hexdigest(),cutoff=s['ActualCutoff'],cost=cfg['Cost'],balance=s['EndingBalance'],dd=s['MaxEquityDDPct'],closed_dd=s['MaxClosedDDPct'],margin=s['MaxObservedMarginPct'],baskets=s['AcceptedBaskets'],baskets_month=s['AcceptedBaskets']/((year-2012)*12+(11 if year==2026 else 12)),pf=s['PF'],orders=s['Orders'],max_positions=r['Diagnostics']['MaximumSimultaneousPositions'],max_notional=r['Diagnostics']['MaximumGrossEntryNotionalUSD'],ledger_residual=res,annual=r['Annual'],handoff=r['SeedAudit']['GraduatedUtc'],handoff_balance=r['SeedAudit']['GraduationBalance'],mc_paths=4000,mc_p95=float(np.percentile(dd,95)*100),mc_ge60=int(np.count_nonzero(np.asarray(dd)>=.6)),admission_states=dict(collections.Counter(x['State'] for x in ad)),admissions=len(ad))
 if year==2026:
  h=r['SeedAudit']['GraduatedUtc'];g=sum(t['Entry']>=h for t in r['Ledger']);out.update(growth_baskets=g,growth_per_month=g/90)
 results.append(out);print(json.dumps({k:v for k,v in out.items() if k!='annual'}),flush=True)
(D/'NATIVE_AUDITS.json').write_text(json.dumps(results,indent=2))
