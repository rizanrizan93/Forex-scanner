from pathlib import Path
import numpy as np,pandas as pd,gzip,json,math,hashlib
ROOT=Path(__file__).resolve().parent
START=pd.Timestamp('2012-01-01',tz='UTC')
def audit(p):
 a=json.load(gzip.open(p,'rt'));s=a['Summary'];l=a['Ledger'];end=pd.Timestamp(s['ActualCutoff']);n=(end.ceil('D')-START).days;assert n>0;filled=sum(x['AcceptedChildren']>0 for x in l);res=100+math.fsum(x['Pnl'] for x in l)-s['EndingBalance'];assert len(l)==s['Baskets'] and filled==s['AcceptedBaskets'];assert s['TotalContributions']==100 and not a['CashFlows'];assert abs(res)<.05;assert not a['Errors'] and not s['ErrorCount'] and not s['OpenPositions'] and not s['AccountingBlock'] and not s['Quarantined'] and not any(a['BtcResearchStatus'].values());assert all(START<=pd.Timestamp(x['Entry'])<=pd.Timestamp(x['Exit'])<=end for x in l)
 days=np.zeros(n);month={m.strftime('%Y-%m'):0 for m in pd.date_range(START,end-pd.Timedelta(seconds=1),freq='MS')}
 for x in l:
  day=min(n-1,(pd.Timestamp(x['Exit']).normalize()-START).days);days[day]+=x['Pnl'];month[pd.Timestamp(x['Entry']).strftime('%Y-%m')]+=int(x['AcceptedChildren']>0)
 cash=100+np.r_[0,np.cumsum(days)];mc=[]
 if (cash>0).all():
  lr=np.log(cash[1:]/cash[:-1])
  for block in [20,60]:
   rng=np.random.default_rng(20261130+block);ends=[];dd=[]
   for _ in range(10):
    ix=(rng.integers(0,n,(100,(n+block-1)//block))[:,:,None]+np.arange(block))%n;z=np.cumsum(lr[ix.reshape(100,-1)[:,:n]],axis=1);peak=np.maximum.accumulate(np.maximum(z,0),axis=1);ends.extend(100*np.exp(z[:,-1]));dd.extend(100*(1-np.exp(np.min(z-peak,axis=1))))
   mc.append(dict(block_days=block,paths=1000,balance_p05_p50_p95=np.quantile(ends,[.05,.5,.95]).tolist(),closed_daily_dd_p05_p50_p95=np.quantile(dd,[.05,.5,.95]).tolist(),closed_daily_dd_ge60_pct=float(100*np.mean(np.array(dd)>=60))))
 return dict(file=str(p.relative_to(ROOT)),sha256=hashlib.file_digest(p.open('rb'),'sha256').hexdigest(),summary=s,seed_audit=a['SeedAudit'],ledger_residual=res,filled_baskets=filled,monthly_mean=filled/len(month),annual=a['Annual'],monthly=month,mc_closed_daily=mc)
def main():
 rows=[];fail=[]
 for p in sorted((ROOT/'native_runs').glob('profit*/**/*cost*.json.gz')):
  try:
   x=audit(p);rows.append(x);print(p.name,x['summary']['EndingBalance'],x['summary']['MaxEquityDDPct'],x['filled_baskets'],x['ledger_residual'],flush=True)
  except Exception as e:fail.append([str(p),repr(e)]);print('FAIL',p,repr(e),flush=True)
 out={'classification':'ACTUAL_NATIVE_CSHARP_SYNTHETIC_M1','results':rows,'audit_failures':fail,'mc_note':'20/60 day circular block bootstrap of realized daily cash returns; not floating equity simulation or independent OOS'};(ROOT/'profit_priority_native_verified.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
