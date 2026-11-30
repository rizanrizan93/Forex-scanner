"""Daily return diagnostic from verified native basket ledgers. NOT an order replay.
Each sleeve is a distinct historical wallet; mixing its daily return is a proxy.
Parameter selection only 2012-2015, both cost paths, then locked through 2018.
"""
from pathlib import Path
from datetime import date,datetime,timedelta
import hashlib,base64,gzip,json,re,itertools,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
BEGIN=date(2012,1,1); END=date(2019,1,1); SPLIT=date(2016,1,1)
DAYS=(END-BEGIN).days; TRAIN=(SPLIT-BEGIN).days
SOURCES={
 'neighbor':('research/rizan_regime_addon_expansion_20261130/NEIGHBOR_ROUTER_SOURCE_AND_RECEIPTS.md','8154d447a183049e98dc1d23902cedaa0f6508c3'),
 'router':('research/rizan_regime_addon_expansion_20261130/ROUTER_7300_NATIVE_RECEIPTS.md','7efacfea0bb94e63e02a1b4b542bbc532465f77e'),
 'g25':('research/bull_bear_compounding_20261130/G25F35_PATH_B_LEDGER_EVIDENCE.md','5db0ce01fff0db7c5bb28dfd0dde3a0bb2bbc258')}
def records(key):
 path,expected=SOURCES[key]; b=(ROOT/path).read_bytes()
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==expected
 out={}
 for m in re.finditer(rb'^FILE (\S+) ([a-f0-9]{64})\r?\n(.*?)\r?\nEND(?:\r?\n|$)',b,re.M|re.S):
  p=m[1].decode(); raw=base64.b64decode(m[3]);assert hashlib.sha256(raw).hexdigest()==m[2].decode(),p
  if p.endswith('.json.gz') and ('native_verified' in p or '_ledger.json.gz' in p):out[p]=json.loads(gzip.decompress(raw))
 return out
def daily(ledger,summary):
 assert summary['TotalContributions']==100 and summary['OpenPositions']==0 and summary['ErrorCount']==0
 assert abs(100+sum(t['Pnl'] for t in ledger)-summary['EndingBalance'])<.05
 p=np.zeros(DAYS)
 for t in ledger:
  assert t['Entry']<=t['Exit']
  i=(date.fromisoformat(t['Exit'][:10])-BEGIN).days
  assert 0<=i<DAYS,(t['Exit'],i)
  p[i]+=t['Pnl']
 b=100+np.r_[0,np.cumsum(p)];assert np.min(b)>0
 return b[1:]/b[:-1]-1
def load():
 rows={}; n=0; proof=[]
 for key in ('neighbor','router'):
  for name,obj in records(key).items():
   for x in obj['results']:
    f=x['file'];m=re.search(r'(7200|7201|7202|7300).*?cost([12])',f)
    assert m,f
    k=(m[1],int(m[2]));assert k not in rows
    rows[k]=daily(x['ledger'],x['summary']);n+=len(x['ledger'])
    proof.append([k[0],k[1],len(x['ledger']),x['summary']['EndingBalance'],x['sha256']])
 for name,obj in records('g25').items():
  c=int(re.search(r'G25F35_B([12])',name)[1]);k=('G25F35',c)
  rows[k]=daily(obj['Ledger'],obj['Summary']);n+=len(obj['Ledger'])
  proof.append([k[0],k[1],len(obj['Ledger']),obj['Summary']['EndingBalance']])
 names=['7200','7201','7202','7300','G25F35']
 return names,np.array([[rows[(name,c)] for name in names] for c in (1,2)]).transpose(0,2,1),n,proof
# Scores exclude today's realized return. A 10-observation shrink discourages small samples.
def base_scores(x,look,pen):
 z=np.log1p(x);a=np.concatenate([np.zeros((2,1,x.shape[2])),np.cumsum(z,axis=1)],axis=1)
 b=np.concatenate([np.zeros((2,1,x.shape[2])),np.cumsum(np.minimum(z,0)**2,axis=1)],axis=1)
 t=np.arange(x.shape[1]);i=np.maximum(0,t-look);den=(t-i+10)[None,:,None]
 s=(a[:,t]-a[:,i])/den-pen*np.sqrt(np.maximum(0,(b[:,t]-b[:,i])/den))
 return s.min(axis=0)
def make_weights(x,look,pen,top,floor,interval):
 s=base_scores(x,look,pen);n,m=s.shape
 rank=np.argsort(-s,axis=1,kind='stable')[:,:top]
 w=np.zeros((n,m));chosen=np.take_along_axis(s,rank,axis=1)>floor
 np.put_along_axis(w,rank,chosen.astype(float),axis=1)
 den=w.sum(axis=1,keepdims=True);w=np.divide(w,den,out=np.zeros_like(w),where=den>0)
 # Prespecified warmup. At t=0 only the initial equal weight is used.
 w[:min(60,n)]=1/m
 return w[(np.arange(n)//interval)*interval]
def run(x,w,guard,factor):
 # Shared diagnostic weights across costs; risk based on the worst past synthetic DD.
 bal=np.ones(2)*100;peak=bal.copy();md=np.zeros(2);old=np.zeros(w.shape[1]);annual={};rets=[];bs=[];weights=[];switches=0
 for i in range(len(w)):
  scale=factor if np.max(1-bal/peak)>=guard else 1.
  wi=w[i]*scale;turn=(np.abs(wi-old).sum()+abs(wi.sum()-old.sum()))/2
  rr=x[:,i,:]@wi-.001*turn;bal*=1+rr
  peak=np.maximum(peak,bal);md=np.maximum(md,1-bal/peak)
  if i and np.any((wi>0)!=(old>0)):switches+=1
  old=wi;rets.append(rr.tolist());bs.append(bal.tolist());weights.append(wi.tolist())
  annual[str((BEGIN+timedelta(days=i)).year)]=bal.tolist()
 return dict(ending=bal.tolist(),closed_daily_dd=md.tolist(),annual=annual,returns=rets,balances=bs,weights=weights,switches=switches)
def compact(r):return {k:v for k,v in r.items() if k not in ('returns','balances','weights')}
def montecarlo(r):
 a=np.array(r['returns']);n=len(a);out=[]
 for block in [20,60,120]:
  rng=np.random.default_rng(20261130+block);res=[]
  for _ in range(10):
   starts=rng.integers(0,n,(100,(n+block-1)//block));ix=((starts[:,:,None]+np.arange(block))%n).reshape(100,-1)[:,:n]
   c=np.cumsum(np.log1p(a[ix]),axis=1);pk=np.maximum.accumulate(np.maximum(c,0),axis=1)
   res.extend(np.stack([100*np.exp(c[:,-1]),1-np.exp(np.min(c-pk,axis=1))],axis=1))
  v=np.array(res)
  out.append(dict(block_days=block,paths=1000,balance_p05=np.quantile(v[:,0,:],.05,axis=0).tolist(),balance_p50=np.quantile(v[:,0,:],.5,axis=0).tolist(),dd_ge60=(v[:,1,:]>=.6).mean(axis=0).tolist()))
 return out
def main():
 names,x,rows,proof=load()
 # 4 x 4 x 4 x 3 x 3 = 576 distinct weight policies, each tested with six guards.
 # Evaluate all train policies in batches across configs; no ranking from held-out returns.
 pars=list(itertools.product([20,60,120,252],[0,.25,.5,1],[1,2,3,5],[-.002,0,.001],[1,5,20]))
 W=np.stack([make_weights(x[:,:TRAIN],*p) for p in pars])
 candidates=[]; guards=list(itertools.product([.2,.3,.4],[.35,.7]))
 for guard,factor in guards:
  b=np.full((len(pars),2),100.);peak=b.copy();md=np.zeros_like(b);old=np.zeros((len(pars),len(names)))
  for t in range(TRAIN):
   scale=np.where(np.max(1-b/peak,axis=1)>=guard,factor,1.)
   w=W[:,t,:]*scale[:,None]
   turnover=(np.abs(w-old).sum(axis=1)+np.abs(w.sum(axis=1)-old.sum(axis=1)))/2
   b*=1+w@x[:,t,:].T-.001*turnover[:,None];peak=np.maximum(peak,b);md=np.maximum(md,1-b/peak);old=w
  for j,p in enumerate(pars):
   candidates.append(dict(params=list(p)+[guard,factor],train_ending=b[j].tolist(),train_max_dd=float(md[j].max()),score=float(np.log(b[j]/100).min())))
 eligible=sorted([c for c in candidates if c['train_max_dd']<=.4],key=lambda c:(-c['score'],c['train_max_dd']))
 assert eligible
 best=eligible[0];p=best['params'];full=run(x,make_weights(x,*p[:5]),*p[5:]);train=run(x[:,:TRAIN],make_weights(x[:,:TRAIN],*p[:5]),*p[5:])
 assert np.array_equal(np.array(train['weights']),np.array(full['weights'][:TRAIN]))
 assert np.array_equal(np.array(train['balances']),np.array(full['balances'][:TRAIN]))
 assert np.allclose(best['train_ending'],train['ending'])
 bench={n:compact(run(x,np.broadcast_to(np.eye(len(names))[i],(DAYS,len(names))),2,1)) for i,n in enumerate(names)}
 eq=compact(run(x,np.ones((DAYS,len(names)))/len(names),2,1))
 out=dict(classification='DAILY_SETTLED_RETURN_PROXY_NOT_NATIVE',archived_baskets=rows,source_proof=proof,configurations=len(candidates),training_eligible=len(eligible),train_days=TRAIN,total_days=DAYS,selection=best,continuous=compact(full),test_growth=(np.array(full['ending'])/np.array(train['ending'])).tolist(),prefix_exact=True,benchmarks_with_turnover_charge=bench,equal_weight=eq,mc_fixed_realized_policy_returns=montecarlo(full),limitations=['Historical module pool reused; no independent OOS.','Separate path-dependent wallets, no shared-wallet order replay.','Closed daily DD, not floating equity DD.','Monte Carlo resamples chosen realized portfolio returns; no new order paths.','No 7841 raw daily ledger available in these GitHub records.'],all_training=candidates)
 Path('DAILY_ROUTER_ACTUAL.json').write_text(json.dumps(out,indent=2)+'\n')
 summary={k:v for k,v in out.items() if k not in ('all_training','benchmarks_with_turnover_charge','source_proof')}
 print('DAILY_ROUTER_ACTUAL_SUMMARY '+json.dumps(summary,separators=(',',':')))
if __name__=='__main__':main()
