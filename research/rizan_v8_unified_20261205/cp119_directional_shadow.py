"""Diagnostic: original incumbent signal tape, approximate single-position shadows.
Native V4 AdaptiveGrowthBrain Outcome geometry/cost rules (not full basket fills).
Strict matured paired evidence. No trade changes; no financial counterfactual.
"""
import pathlib,json,hashlib,collections,heapq,math,gc,os
import numpy as np,pandas as pd
P=pathlib.Path(os.environ.get('CP119_OUTPUT','/mnt/data/cp119')); D=pathlib.Path(os.environ.get('CP119_MARKET','/mnt/data/cp117_freeze_work/november_research/data/corrected')); T=pathlib.Path(os.environ.get('CP119_TAPES','/mnt/data/cp118')); CUT=int(pd.Timestamp('2016-01-01',tz='UTC').timestamp()/60)

def load(n):
 f=D/f'{n}_2012_2026.csv';cols=['timestamp','open','high','low','close']+(['spread'] if n=='xau' else []); chunks=[]
 for d in pd.read_csv(f,usecols=cols,chunksize=200000):
  t=pd.to_datetime(d.timestamp,format='ISO8601',utc=True).astype('int64').to_numpy()//60000000000
  a=d[cols[1:]].to_numpy();chunks.append((t,a))
 t=np.concatenate([c[0] for c in chunks]);a=np.concatenate([c[1] for c in chunks]);del chunks;assert np.all(np.diff(t)>0);return t,a

def outcome(t,a,j,at,side,atr,anchor,xau,c):
 sp=a[j,4] if xau else .00001 # EUR feed has no spread field; proxy, not certified V4 cost model
 slip=(.1 if xau else .00001)*c;fee=(.12 if xau else .00006)*c;ent=a[j,0]+(sp*c if side>0 else 0)+side*slip
 dist=max(.5,2.4*atr,side*(ent-anchor)) if xau else .845*atr
 if dist<=0:return None
 stop=ent-side*dist;target=ent+side*dist*(4.5 if xau else 10);deadline=min(at+(480 if xau else 240),at//1440*1440+1200-int(xau))
 for k in range(j,len(t)):
  sh=(a[k,4] if xau else .00001)*c if side<0 else 0;o,hi,lo=a[k,:3]+sh;q=None
  if side*(o-stop)<=0:q=o
  elif side*(o-target)>=0:q=target
  elif t[k]>=deadline:q=o
  elif side*((lo if side==1 else hi)-stop)<=0:q=stop
  elif side*((hi if side==1 else lo)-target)>=0:q=target
  if q is not None:return int(t[k])+1,float((side*(q-ent)-slip-fee)/(dist+slip+fee))
 return None

def scan(sig,t,a,xau):
 h=collections.defaultdict(lambda:collections.deque(maxlen=120));pending=[];out=[];pairs=[]
 for i,s in enumerate(sig):
  at=int(pd.Timestamp(s['At']).timestamp()/60);side=s['Side'];j=np.searchsorted(t,at)
  if j>=len(t):break
  while pending and pending[0][0]<at:
   _,_,ss,n,b=heapq.heappop(pending);h[ss].append([n,b])
  v=np.array(h[side]);n=len(v);short=float(v[-16:].mean(axis=0).min()) if n else 0.;long=float(v[-64:].mean(axis=0).min()) if n else 0.;decay=n>=32 and short<-.05 and short<long-.15
  out.append({'at':s['At'],'side':side,'count':n,'short':short,'long':long,'decay':bool(decay)})
  if t[j]!=at:continue
  args=(t,a,j,at,side,s['Atr'] if xau else s['Distance'],s['Anchor'],xau)
  b1=outcome(*args,1);b2=outcome(*args,2)
  if b1 and b2:
   settle=max(b1[0],b2[0]);heapq.heappush(pending,(settle,i,side,b1[1],b2[1]));pairs.append({'at':s['At'],'side':side,'settle':settle,'R1':b1[1],'R2':b2[1],'decay':bool(decay)})
 return out,pairs

res={};allrows={}
P.mkdir(parents=True,exist_ok=True)
for n in ['xau','eur']:
 t,a=load(n);sig=json.load(open(T/f'fresh_{n}_tape.json'))['Signals'];sig=[s for s in sig if s['At']>='2012-01-01'];out,pairs=scan(sig,t,a,n=='xau');ix=np.searchsorted(t,CUT);pre,pp=scan([s for s in sig if s['At']<'2016-01-01'],t[:ix],a[:ix],n=='xau');assert pre==[x for x in out if x['at']<'2016-01-01'];assert pp==[p for p in pairs if p['settle']<=CUT];summary=[]
 for year in range(2012,2027):
  for side in [-1,1]:
   s=[x for x in pairs if x['at'].startswith(str(year)) and x['side']==side];z=[x for x in s if x['decay']];summary.append({'year':year,'side':side,'paired':len(s),'flags':len(z),'R1':sum(x['R1'] for x in s),'R2':sum(x['R2'] for x in s),'flag_R1':sum(x['R1'] for x in z),'flag_R2':sum(x['R2'] for x in z)})
 res[n]={'signals':len(out),'pairs':len(pairs),'prefix_decisions':len(pre),'prefix_pairs':len(pp),'prefix_exact':True,'summary':summary};allrows[n]={'decisions':out,'pairs':pairs};print(n,len(out),len(pairs),'prefix',len(pre),len(pp),flush=True);del a,t;gc.collect()
(P/'directional_shadow.json').write_text(json.dumps({'classification':'incumbent signal tape and approximate single-position paired shadows; no native financial replay, EUR spread proxy, tape generator provenance not newly verified','result':res},indent=2));(P/'directional_shadow_rows.json').write_text(json.dumps(allrows));print('DONE',flush=True)
