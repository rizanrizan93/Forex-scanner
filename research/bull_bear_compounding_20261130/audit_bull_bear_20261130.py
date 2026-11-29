"""Phase-A receipt reconciliation + circular block bootstrap of settled daily cash returns.
Not floating-equity Monte Carlo or independent OOS. Full historical input truncated physically."""
from pathlib import Path
import numpy as np,pandas as pd,gzip,json,math,hashlib,re
ROOT=Path(__file__).resolve().parent
START=pd.Timestamp('2012-01-01',tz='UTC');END=pd.Timestamp('2019-01-01',tz='UTC');N=(END-START).days

def audit(p):
 a=json.load(gzip.open(p,'rt'));s=a['Summary'];l=a['Ledger'];filled=sum(x['AcceptedChildren']>0 for x in l);res=100+math.fsum(x['Pnl'] for x in l)-s['EndingBalance'];assert len(l)==s['Baskets'] and filled==s['AcceptedBaskets'];assert s['TotalContributions']==100 and not a['CashFlows'];assert abs(res)<.05;assert not a['Errors'] and not s['ErrorCount'] and not s['OpenPositions'] and not s['AccountingBlock'] and not s['Quarantined'] and not any(a['BtcResearchStatus'].values());assert pd.Timestamp(s['ActualCutoff'])==END;assert all(START<=pd.Timestamp(x['Entry'])<=pd.Timestamp(x['Exit'])<=END for x in l)
 days=np.zeros(N);month={m.strftime('%Y-%m'):0 for m in pd.date_range(START,END-pd.Timedelta(days=1),freq='MS')};by_side={};bal=100.;prof=s['cfg']['Name'];base=7201 if 'BASE7201' in prof else int(re.search(r'_(7[0-9]{3})(?:_|$)',prof).group(1));dtype=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);lookup={}
 for sym,name in [(0,'EURUSD'),(1,'XAUUSD')]:
  f=ROOT/'native_seed'/f'base{base}_symbol{sym}.bin'
  if f.exists():lookup.update({(name,int(x['t'])):int(x['side']) for x in np.fromfile(f,dtype=dtype)})
 for x in l:
  day=min(N-1,(pd.Timestamp(x['Exit']).normalize()-START).days);days[day]+=x['Pnl'];t=pd.Timestamp(x['Entry']);side=lookup.get((x['Symbol'],t.value//60_000_000_000),0);k=f'{x["Symbol"]}_{"BUY" if side>0 else "SELL" if side<0 else "UNKNOWN"}';b=by_side.setdefault(k,[]);b.append(x['Pnl']/bal);bal=x['BalanceAfter'];month[t.strftime('%Y-%m')]+=int(x['AcceptedChildren']>0)
 cash=100+np.r_[0,np.cumsum(days)];lr=np.log(cash[1:]/cash[:-1]);mc=[]
 if (cash>0).all():
  for block in [20,60]:
   rng=np.random.default_rng(20261130+block);end=[];dd=[]
   for _ in range(10):
    ix=(rng.integers(0,N,(100,(N+block-1)//block))[:,:,None]+np.arange(block))%N;z=np.cumsum(lr[ix.reshape(100,-1)[:,:N]],axis=1);peak=np.maximum.accumulate(np.maximum(z,0),axis=1);end.extend(100*np.exp(z[:,-1]));dd.extend(100*(1-np.exp(np.min(z-peak,axis=1))))
   mc.append(dict(block_days=block,paths=1000,balance_p05_p50_p95=np.quantile(end,[.05,.5,.95]).tolist(),closed_daily_dd_p05_p50_p95=np.quantile(dd,[.05,.5,.95]).tolist(),closed_daily_dd_ge60_pct=float(100*np.mean(np.array(dd)>=60))))
 return dict(file=str(p.relative_to(ROOT)),sha256=hashlib.file_digest(p.open('rb'),'sha256').hexdigest(),summary=s,seed_audit=a['SeedAudit'],ledger_residual=res,filled_baskets=filled,monthly_mean=filled/84,annual=a['Annual'],monthly=month,side_attribution={k:dict(n=len(v),mean_return_pct=float(100*np.mean(v)),normalized_pf=sum(max(0,x) for x in v)/max(1e-12,sum(max(0,-x) for x in v)),wins=sum(x>0 for x in v)) for k,v in by_side.items()},mc_closed_daily=mc,ledger=l)

def main():
 rows=[];fail=[]
 for p in sorted((ROOT/'native_runs').glob('bull_bear_*/*cost*.json.gz')):
  try:
   x=audit(p);rows.append(x);print(p.name,x['summary']['EndingBalance'],x['summary']['MaxEquityDDPct'],x['filled_baskets'],x['ledger_residual'],flush=True)
  except Exception as e:fail.append([str(p),repr(e)]);print('FAIL',p,e,flush=True)
 out={'classification':'ACTUAL_NATIVE_CSHARP_SYNTHETIC_M1_PHASE_A','results':rows,'audit_failures':fail,'mc_note':'20/60 day circular block bootstrap of realized daily cash returns, not floating equity DD'};(ROOT/'bull_bear_native_verified_20261130.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
