"""V6 exploratory cross-asset residual H1 screen; overlapping shadows, not portfolio/native P&L.
The entire fixed candidate universe is evaluated, decisions use strictly matured outcomes only.
"""
from pathlib import Path
import numpy as np,pandas as pd,math,collections,heapq,json,sys,gc,hashlib,time
R=Path(__file__).resolve().parent;sys.path.insert(0,str(R/'cp57/dependencies'))
from cp42_seed import simulate
START=int(pd.Timestamp('2012-01-01',tz='UTC').value//60000000000);MID=int(pd.Timestamp('2019-01-01',tz='UTC').value//60000000000);END=int(pd.Timestamp('2026-11-13T03:00:00Z').value//60000000000)
FILES=['eur_2012_2026.csv','xau_2012_2026.csv'];VECS=[(.75,3.,240),(1.25,5.,480)]
def bars(path):
 ps=[]
 for d in pd.read_csv(path,usecols=['timestamp','open','high','low','close'],chunksize=150000):
  d['t']=pd.to_datetime(d.pop('timestamp').str[:19],format='%Y-%m-%d %H:%M:%S',utc=True).dt.floor('h');d['n']=1;ps.append(d.groupby('t').agg(open=('open','first'),high=('high','max'),low=('low','min'),close=('close','last'),n=('n','sum')))
 b=pd.concat(ps).groupby(level=0).agg(open=('open','first'),high=('high','max'),low=('low','min'),close=('close','last'),n=('n','sum'));pc=b.close.shift().fillna(b.open);b['atr']=pd.concat([b.high-b.low,(b.high-pc).abs(),(b.low-pc).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();b['strength']=(b.close.ewm(span=20,adjust=False).mean()-b.close.ewm(span=80,adjust=False).mean())/b.atr;b.index+=pd.Timedelta(hours=1);return b

def features(root):
 b=[bars(root/f) for f in FILES];idx=b[0].index[b[0].n==60].intersection(b[1].index[b[1].n==60]);b=[x.loc[idx] for x in b];return b

def load(path,sid):
 cols=['timestamp','open','high','low']+(['spread'] if sid else []);chunks=[[],[],[],[],[]]
 for d in pd.read_csv(path,usecols=cols,chunksize=150000):
  vals=[pd.to_datetime(d.timestamp.str[:19],format='%Y-%m-%d %H:%M:%S',utc=True).array.asi8//60000000000,d.open.to_numpy(),d.high.to_numpy(),d.low.to_numpy(),np.maximum(d.spread.to_numpy(),0) if sid else np.full(len(d),.00001)]
  for a,b in zip(chunks,vals):a.append(b)
 return tuple(np.concatenate(x) for x in chunks)

def screen(b,data,sid,cut):
 t,o,h,l,sp=data;cur=b[sid];other=b[1-sid];tm=cur.index.asi8//60000000000;ix=np.searchsorted(t,tm);j=np.minimum(ix,len(t)-1);base=(tm>=START)&(tm<cut)&(ix<len(t))&(t[j]==tm)&(cur.index.dayofweek<5)&(cur.index.hour>=7)&(cur.index.hour<17)&(cur.atr>0)&np.isfinite(cur.strength)
 events=collections.defaultdict(list);registry={};candidate=0
 for lag in (4,12,24):
  a=np.log(cur.close).diff(lag);q=np.log(other.close).diff(lag);beta=(a.rolling(240,min_periods=200).cov(q)/q.rolling(240,min_periods=200).var()).shift(1);res=a-beta*q;z=(res-res.shift(1).rolling(240,min_periods=200).mean())/res.shift(1).rolling(240,min_periods=200).std()
  for th in (1.5,2.,2.5):
   sign=np.where((z>=th)&(z.shift()<th),1,np.where((z<=-th)&(z.shift()>-th),-1,0))
   for mode in ('follow','fade'):
    side=sign if mode=='follow' else -sign
    for ctx in ('all','aligned','range'):
     mask=base&(side!=0)
     if ctx=='aligned':mask&=cur.strength*side>.7
     if ctx=='range':mask&=cur.strength.abs()<.7
     rows=np.flatnonzero(mask.to_numpy())
     for vi,vec in enumerate(VECS):
      candidate+=1;registry[candidate]=[sid,lag,th,mode,ctx,vi]
      for k in rows:events[int(tm[k])].append((candidate,int(k),int(side[k]),vi))
 hist=collections.defaultdict(lambda:collections.deque(maxlen=128));pending=[];seq=0;choices=[];total=0;counts=collections.Counter();sums=collections.defaultdict(lambda:[0.,0.]);closed=collections.Counter();yearly=collections.defaultdict(lambda:[0,0.,0.]);candidate_summaries={}
 for at,ev in sorted(events.items()):
  while pending and pending[0][0]<at:
   av,_,key,r1,r2=heapq.heappop(pending);hist[key].append((r1,r2))
  best=None
  for key,k,side,vi in ev:
   arr=np.asarray(hist[key]);n=len(arr)
   if n<32:continue
   score=arr.mean(axis=0)-arr.std(axis=0,ddof=1)/math.sqrt(n)
   if np.min(score)>0:
    rank=(float(np.min(score)),-key)
    if best is None or rank>best[0]:best=(rank,key,k,side,vi,n)
  for key,k,side,vi in ev:
   atr=float(cur.atr.iloc[k]);anchor=float(cur.low.iloc[k]-.03*atr if side>0 else cur.high.iloc[k]+.03*atr);i=int(ix[k]);sl,tp,hold=VECS[vi]
   if side*(o[i]-anchor)<=0:continue
   a,r1,*_=simulate(t,o,h,l,sp,i,side,atr,anchor,sid,sl,tp,hold,1);q,r2,*_=simulate(t,o,h,l,sp,i,side,atr,anchor,sid,sl,tp,hold,2);av=max(int(a),int(q));total+=2;counts[key]+=1
   if av<cut:closed[key]+=1;sums[key][0]+=float(r1);sums[key][1]+=float(r2)
   heapq.heappush(pending,(av,seq,key,float(r1),float(r2)));seq+=1
   if best is not None and (key,k,side,vi)==best[1:5]:
    score=best[0][0];n=best[5];choices.append([at,sid,key,k,side,vi,score,n,atr,anchor,av,float(r1),float(r2)])
    if av<cut:
     y=int(cur.index[k].year);p=yearly[y];p[0]+=1;p[1]+=float(r1);p[2]+=float(r2)
 for key,desc in registry.items():candidate_summaries[str(key)]={'definition':desc,'shadows':counts[key],'settled':closed[key],'R_sum_1x':sums[key][0],'R_sum_2x':sums[key][1]}
 return choices,{'configs':candidate,'raw_events':sum(len(v) for v in events.values()),'cost_evaluations':total,'decisions':len(choices),'settled_selected':sum(v[0] for v in yearly.values()),'annual_R':dict(yearly),'config_diagnostics':candidate_summaries}

if __name__=='__main__':
 start=time.monotonic();full=features(R/'inputs');prefix_dir=R/'physical2019';prefix=features(prefix_dir);audit={};choices=[]
 for sid,f in enumerate(FILES):
  a=load(R/'inputs'/f,sid);rows,z=screen(full,a,sid,END);del a;gc.collect();print('FULL',sid,{k:v for k,v in z.items() if k!='config_diagnostics'},flush=True)
  a=load(prefix_dir/f,sid);assert a[0][-1]<MID;p,q=screen(prefix,a,sid,MID);del a;gc.collect();# decision fields only: unsettled future shadow outcomes may differ at cutoff
  assert [x[:10] for x in rows if x[0]<MID]==[x[:10] for x in p],('prefix mismatch',sid)
  audit[str(sid)]={'full':z,'prefix':{k:v for k,v in q.items() if k!='config_diagnostics'},'physical_prefix_decisions_exact':True};choices.extend(rows);print('PREFIX PASS',sid,len(p),flush=True)
 (R/'intermarket_screen_audit.json').write_text(json.dumps(audit,indent=2)+'\n');(R/'intermarket_choices.json').write_text(json.dumps(choices)+'\n');print('TOTAL_SECONDS',time.monotonic()-start,flush=True)
