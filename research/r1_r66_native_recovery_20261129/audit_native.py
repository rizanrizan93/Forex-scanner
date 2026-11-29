"""Audit executed C# receipts; bootstrap normalized daily realized cash returns.
The bootstrap uses cash ledger (closed/realized), not full floating DD or simulated market path.
No promotion if native target, DD and full basket counts do not all pass.
"""
from pathlib import Path
import json,gzip,math,hashlib
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent
START=pd.Timestamp('2012-01-01',tz='UTC');END=pd.Timestamp('2026-11-13T03:00:00Z');MONTHS=179

def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def stress(a,seed,cutoff):
 # use settled basket ledger P&L by exit day, not floating equity.
 n=((cutoff-pd.Timedelta(seconds=1)).normalize()-START).days+1; days=np.zeros(n)
 for l in a['Ledger']:
  d=(pd.Timestamp(l['Exit']).normalize()-START).days
  if 0<=d<n:days[d]+=l['Pnl']
 bal=100+np.r_[0,np.cumsum(days)]
 if (bal<=0).any():return {'error':'nonpositive cash reconstructed from basket exits'}
 logret=np.log(bal[1:]/bal[:-1]);out=[]
 for block in [20,60]:
  rng=np.random.default_rng(seed+block);b=[];dd=[]
  for _ in range(10):
   starts=rng.integers(0,n,(100,(n+block-1)//block));idx=(starts[:,:,None]+np.arange(block))%n;cum=np.cumsum(logret[idx.reshape(100,-1)[:,:n]],axis=1);peak=np.maximum.accumulate(np.maximum(cum,0),axis=1);b.extend(100*np.exp(cum[:,-1]));dd.extend(100*(1-np.exp(np.min(cum-peak,axis=1))))
  out.append(dict(block_days=block,paths=1000,balance_q=np.quantile(b,[.05,.5,.95]).tolist(),closed_daily_dd_q=np.quantile(dd,[.05,.5,.95]).tolist(),closed_daily_dd_ge60_pct=100*float(np.mean(np.array(dd)>=60))))
 return out

def audit(p):
 a=json.load(gzip.open(p,'rt'));s=a['Summary'];q=a['SeedAudit'];l=a['Ledger'];res=100+math.fsum(x['Pnl'] for x in l)-s['EndingBalance'];bc=sum(x['AcceptedChildren']>0 for x in l);errs=a['Errors'];assert len(l)==s['Baskets'] and bc==s['AcceptedBaskets'];assert s['TotalContributions']==100 and not a['CashFlows'];assert abs(res)<.05;assert not errs and not s['ErrorCount'] and not s['OpenPositions'] and not s['AccountingBlock'] and not s['Quarantined'] and not any(a['BtcResearchStatus'].values());cutoff=pd.Timestamp(s['ActualCutoff']);expected=min(END,pd.Timestamp(f"{s['cfg']['LastYear']+1}-01-01",tz='UTC'));assert cutoff==expected;assert all(x['Entry']<=x['Exit'] for x in l)
 # Actual native floating DD measured on synthetic intrabar marks (not the bootstrap DD).
 bymonth={m.strftime('%Y-%m'):0 for m in pd.date_range(START.normalize(),(cutoff-pd.Timedelta(seconds=1)).normalize(),freq='MS')}
 for x in l:
  if x['AcceptedChildren']>0:bymonth[x['Entry'][:7]]+=1
 early=sum(x['AcceptedChildren']>0 and x['Entry'][:4]<'2019' for x in l)
 return {'file':str(p.relative_to(ROOT)),'sha256':digest(p),'summary':s,'seed_audit':q,'ledger_residual':res,'filled_baskets':bc,'monthly_mean':bc/len(bymonth),'months':len(bymonth),'period_complete':bool(cutoff==END),'monthly_basket_counts':bymonth,'min15_months':sum(v>=15 for v in bymonth.values()),'early_baskets':early,'annual':a['Annual'],'mc_closed_daily':stress(a,20261129,cutoff),'target_pass':bool(cutoff==END and s['EndingBalance']>=1e10 and s['MaxEquityDDPct']<60 and bc/len(bymonth)>=15),'ledger':l}
if __name__=='__main__':
 r=[]
 for p in sorted((ROOT/'native_runs').rglob('*_cost*.json.gz')):
  if 'prefix2020' in p.parts:continue
  try:
   x=audit(p);r.append(x);s=x['summary'];print(p.name,s['EndingBalance'],s['MaxEquityDDPct'],x['filled_baskets'],x['ledger_residual'],x['target_pass'],flush=True)
  except (EOFError,gzip.BadGzipFile,json.JSONDecodeError) as e:print('INCOMPLETE',p,e,flush=True)
 (ROOT/'native_results_verified.json').write_text(json.dumps({'classification':'ACTUAL_NATIVE_CSHARP_REPLAY_SYNTHETIC_M1_PATHS','monthly_denominator':MONTHS,'mc_note':'circular block bootstrap of normalized settled basket daily cash returns, not floating DD and not full native path reruns','results':r},indent=2))
