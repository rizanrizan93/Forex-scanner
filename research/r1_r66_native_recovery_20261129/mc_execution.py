"""Conditional execution Monte Carlo on fixed historical M1 paths; not a forecast or native C#."""
import json,time
from pathlib import Path
import numpy as np,pandas as pd
from mtm_replay import ROOT,N,IDS,START,SPLIT,MID,replay,pack
P=ROOT/'mtm_cache';pr=np.load(P/'prices.npy',mmap_mode='r');a=np.load(P/'signals.npy');rows=json.loads((ROOT/'mtm_results.json').read_text())['finalists']

def run(c,arr,co,end=N):return replay(pr,arr,np.isin(IDS,c['mods']),c['risk'],c['guard'],c['adaptive'],c['limit'],float(co),0,end,c['seed'])
def boot(l,seed):
 # daily closed net cash P&L proxy, independent of intraday equity; no future prediction.
 n=(N+1439)//1440;d=np.bincount((l[:,1]//1440).astype(int),weights=l[:,4],minlength=n);b=100+np.r_[0,np.cumsum(d)];assert (b>0).all();r=np.log(b[1:]/b[:-1]);out=[]
 for block in [20,60]:
  rng=np.random.default_rng(seed+block);ending=[];dd=[]
  for _ in range(10):
   starts=rng.integers(0,n,(100,(n+block-1)//block));ix=(starts[:,:,None]+np.arange(block))%n;x=np.cumsum(r[ix.reshape(100,-1)[:,:n]],axis=1);p=np.maximum.accumulate(np.maximum(x,0),axis=1);dd.extend(100*(1-np.exp(np.min(x-p,axis=1))));ending.extend(100*np.exp(x[:,-1]))
  out.append(dict(block_days=block,paths=1000,balance_q=np.quantile(ending,[.05,.5,.95]).tolist(),closed_daily_dd_q=np.quantile(dd,[.05,.5,.95]).tolist(),closed_daily_dd_ge60_pct=100*float(np.mean(np.array(dd)>=60))))
 return out

def main():
 st=time.monotonic();out=[]
 for i,row in enumerate(rows[:2]):
  c=row['config'];prefix=[];closed=[]
  for co in [1,2]:
   full=np.load(ROOT/f'mtm_ledger_{i+1}_cost{co}.npy');cut=MID-START;x=run(c,a[a[:,0]<cut],co,cut)[-1];f=full[(full[:,1]<cut)&(full[:,6]!=5)];x=x[x[:,6]!=5];assert x.shape==f.shape and np.allclose(x,f,rtol=1e-10,atol=1e-9),(i,co,x.shape,f.shape);prefix.append(dict(cost=co,trades=len(f),passed=True));closed.append(dict(cost=co,mc=boot(full,20261129+i*10+co)))
  print('PREFIX+BOOT',i+1,prefix,flush=True);rng=np.random.default_rng(20261129+i);paths=[]
  for j in range(100):
   cost=float(rng.triangular(1,1.25,2));drop=float(rng.uniform(0,.1));delay=int(rng.integers(0,3));k=rng.random(len(a))>=drop;v=a[k].copy();v[:,0]+=rng.integers(0,delay+1,len(v));v=v[v[:,0]<N];v=v[np.lexsort((v[:,2],-v[:,7],v[:,0]))];r=pack(run(c,v,cost),0,N);paths.append(dict(path=j,cost=cost,drop=drop,max_delay_min=delay,balance=r['balance'],dd=r['floating_m1_model_dd_pct'],baskets=r['baskets'],stopouts=r['stopouts'],ledger_residual=r['cash_residual']))
   if (j+1)%20==0:print('EXEC_MC',i+1,j+1,round(time.monotonic()-st,1),flush=True)
  q=lambda k:np.quantile([v[k] for v in paths],[.05,.5,.95]).tolist();out.append(dict(rank=i+1,config=c,prefix=prefix,closed_daily_bootstrap=closed,execution_mc=dict(paths=paths,balance_q=q('balance'),floating_m1_dd_q=q('dd'),baskets_q=q('baskets'),dd_ge60_pct=100*float(np.mean([v['dd']>=60 for v in paths])),stopout_paths=sum(v['stopouts']>0 for v in paths),target_pass=sum(v['balance']>=1e10 and v['dd']<60 and v['baskets']>=15*179 for v in paths))))
  (ROOT/'mc_execution_results.json').write_text(json.dumps(dict(status='CONDITIONAL_EXECUTION_MC_NOT_MARKET_PATH_MC',method='100 full M1 replay paths per profile, deterministic historical price path, randomized global cost triangular(1,1.25,2), signal drops 0-10%, per-signal delay 0-2 minutes. These sample execution sensitivity, not new market price sequences. Separate 1000 daily closed-net bootstrap paths per block and cost. No native C#.',results=out),indent=2));print('DONE',i+1,flush=True)
if __name__=='__main__':main()
