'''Conditional block bootstrap of settled basket returns, NOT strategy re-execution or native Monte Carlo.'''
import os
import numpy as np,json,zipfile,math
from pathlib import Path
O=Path(os.environ.get('RIZAN_OUT_DIR','.'));g={'__name__':'mc'}
src=(O/'hybrid.py').read_text().split('res=[]\nwith zipfile')[0]
src=src.replace('cash=peak=orig=100.;','returns=[];cash=peak=orig=100.;').replace('cash+=v;peak=max(cash,peak)','returns.append(v/cash);cash+=v;peak=max(cash,peak)').replace('cash+=v;peak=max(peak,cash)','returns.append(v/cash);cash+=v;peak=max(peak,cash)').replace('return dict(balance=cash,','return dict(returns=returns,balance=cash,')
exec(src,g);g['O']=O/'holdgap';g['A']['XAUUSD']=(*g['A']['XAUUSD'][:-1],.01);g['A']['BTCUSD']=(*g['A']['BTCUSD'][:-1],.03)
rng=np.random.default_rng(291126);B=20;N=10000;out=[]
with zipfile.ZipFile(g['Z']) as z:
 for c in (1,2):
  a=g['sim'](*g['load'](z,c),c,['XAUUSD','BTCUSD']);r=np.array(a.pop('returns'));assert len(r)==sum(a['counts'].values());assert np.isclose(np.prod(1+r)*100,a['balance'],rtol=1e-10)
  assert (r>-1).all();log=np.log1p(r);n=len(log);ends=[];dds=[]
  for _ in range(N//100):
   starts=rng.integers(0,n,size=(100,math.ceil(n/B),1));idx=(starts+np.arange(B))%n;sim=log[idx].reshape(100,-1)[:,:n];path=np.c_[np.zeros(100),np.cumsum(sim,axis=1)];peak=np.maximum.accumulate(path,axis=1);dds.extend((1-np.exp(np.min(path-peak,axis=1)))*100);ends.extend(np.exp(path[:,-1])*100)
  out.append(dict(cost=c,settledReturns=n,originalBalance=a['balance'],originalClosedDD=a['closedDD'],balanceP05P50P95=np.percentile(ends,[5,50,95]).tolist(),closedDDP05P50P95=np.percentile(dds,[5,50,95]).tolist(),shareDDUnder60=float(np.mean(np.array(dds)<60)),shareBalanceAbove1T=float(np.mean(np.array(ends)>=1e12))))
res={'status':'CONDITIONAL_CLOSED_BASKET_BLOCK_BOOTSTRAP_ONLY','blockLength':B,'simulationsPerCost':N,'seed':291126,'limitations':'Resamples already-admitted realized return blocks; no causal re-admission or recalculation of lot, equity, portfolio margin, market impact, or floating DD. Not evidence of deployability, not native Monte Carlo. Historical selection remains in-sample.','results':out};(O/'MC_DIAGNOSTIC.json').write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2))
