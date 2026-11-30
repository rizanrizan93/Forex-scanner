"""Causal shadow scoring on inherited historical signal universe, research only."""
import os,sys,json,heapq,copy
from pathlib import Path
from collections import defaultdict,deque
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D/'recovery/research/phase10m_10512_permanent_freeze'))
from restore_10512 import verify_static,L,codes
from signal_generators import generate,gen,END
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')])
STOPS=[.35,.75,1.25];TARGETS=[1.5,2,3,4,5,8];HOLDS=[30,60,120,240,480]
profile,bases=verify_static(); base=json.loads(profile)[0]; mods={m['Id']:m for m in base['Seed']['Modules']}; families={}
for m in mods.values():families.setdefault((m['Id']-1)//4+1,m)
data=[]; raw=[]
for s,name in enumerate(['eur','xau']):
 d=pd.read_csv(D/'inputs'/f'{name}_2012_2026.csv',usecols=lambda x:x in ['timestamp','open','high','low','close','spread']);d.index=pd.to_datetime(d.pop('timestamp'),utc=True,format='mixed');data.append(d)
for s,d in enumerate(data):
 b=np.frombuffer(bases[s],DT).copy();raw.append((b,np.frombuffer(codes(L['base'][str(s)]),np.uint8)))
 op=generate(d,s,END);cr=gen(d,data[1-s],s,END)
 for mod,v in L['extra'].items():
  if v['symbol']!=s:continue
  a=(op if v['kind']=='open' else cr)[tuple(v['key'])];q=np.zeros(len(a),DT);q['t']=a[:,0];q['symbol']=s;q['side']=a[:,2];q['trend']=1+(int(mod)<<8);q['atr']=a[:,3];q['anchor']=a[:,4];raw.append((q,np.frombuffer(codes(v),np.uint8)))
arr=[]
for d in data:
 t=d.index.asi8//60_000_000_000; o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=d.spread.to_numpy() if 'spread' in d else np.full(len(d),.0001)
 daily=d.close.resample('1D').last().dropna(); e=daily.ewm(span=20,adjust=False).mean()-daily.ewm(span=60,adjust=False).mean(); vol=daily.pct_change().rolling(20).std(); v=vol/vol.shift().rolling(60,min_periods=20).median(); trend=e/(daily*vol.replace(0,np.nan)); reg=np.where(v>1.25,3,np.where(trend>.7,1,np.where(trend<-.7,2,0))); available=(daily.index+pd.Timedelta(days=1)).asi8//60_000_000_000
 arr.append((t,o,h,l,c,sp,available,reg))
rows=[]
for a,admit in raw:
 for q,code in zip(a,admit):
  t=int(q['t']);s=int(q['symbol']);f=int(q['trend'])>>8;side=int(q['side']);orig=(f-1)*4+int(code);m=mods.get(orig) if code else families.get(f)
  if m is None:continue
  tt,o,h,l,c,sp,available,reg=arr[s];i=np.searchsorted(tt,t);j=np.searchsorted(available,t,side='right')-1
  if i>=len(tt) or tt[i]!=t or t%1440>=1200:continue
  r=int(reg[j]) if j>=0 else 0; spread=max(0,float(sp[i])) if np.isfinite(sp[i]) else (.26 if s else .0001); slip=.05 if s else .00001;fee=.03 if s else .00003
  bid=o[i];entry=bid+(spread if side>0 else 0)+side*slip;anchor=q['anchor']+(spread if side<0 else 0)
  if side*(bid-q['anchor'])<=0:continue
  dist=max(STOPS[m['Sl']]*q['atr'],side*(entry-anchor),.5 if s else .00005);stop=entry-side*dist;target=entry+side*TARGETS[m['Tp']]*dist;deadline=min(t+HOLDS[m['Hold']],t-t%1440+1200);end=min(len(tt)-1,np.searchsorted(tt,deadline,side='left')); end=max(i,end)
  pnl=0.
  for k in range(i,end+1):
   offset=0 if side>0 else max(0,float(sp[k])) if np.isfinite(sp[k]) else spread
   low=l[k]+offset;high=h[k]+offset
   if (low<=stop if side>0 else high>=stop):pnl=min(-dist,side*(o[k]+offset-stop)-dist);end=k;break
   if (high>=target if side>0 else low<=target):pnl=side*(target-entry);end=k;break
   if k==end:pnl=side*(c[k]+offset-entry)
  outcome=(pnl-4*fee-3*slip)/(dist+4*fee+3*slip)
  rows.append((t,s,f,r,orig if code else 0,m,q.copy(),int(tt[end])+1,float(outcome)))
rows.sort(key=lambda x:(x[0],x[1],x[2],x[4]));print('SHADOW_ROWS',len(rows),flush=True)

def build(name,window,min_count,threshold,include_new,top_one,boost,cut=None):
 hist=defaultdict(lambda:deque(maxlen=window));pending=[];seq=0;out=[[],[]];registry={};admitted=defaultdict(int);audit=[]
 def score(k,r):
  g=hist[(k,-1)];h=hist[(k,r)];n=len(g);return (sum(g)+sum(h))/(n+len(h)+12),n
 for t,s,f,r,orig,m,q,close,result in rows:
  if cut is not None and t>=cut:break
  while pending and pending[0][0]<=t:
   _,_,k,rr,value=heapq.heappop(pending);hist[(k,-1)].append(value);hist[(k,rr)].append(value)
  key=(s,f);sc,n=score(key,r);seq+=1;heapq.heappush(pending,(close,seq,key,r,result))
  if not orig and (not include_new or n<min_count or sc<threshold):continue
  if orig and top_one and n>=min_count and sc<-.20:continue
  risk=m['Risk']
  if n>=min_count:
   if sc>=threshold:risk=min(3,risk+boost)
   elif sc<0:risk=max(0,risk-1)
  k=(f,s,m['Sl'],m['Tp'],m['Hold'],risk);ident=registry.setdefault(k,len(registry)+1)
  z=q.copy();z['idx']=0;z['trend']=(ident<<8)+(int(q['trend'])&255);out[s].append(z);admitted[(s,f)]+=1;audit.append((t,s,f,orig,risk,round(sc,8),n))
 p=copy.deepcopy(base);p['Id']=name;p['Seed']['Base']=10512;p['Seed']['Modules']=[dict(Id=v,Sl=k[2],Tp=k[3],Hold=k[4],Risk=k[5]) for k,v in registry.items()];return p,out,audit

for name,w,n,th,new,filter_bad,boost in [('adapt_risk',40,16,.15,False,False,1),('adapt_expand',40,16,.25,True,True,1),('adapt_expand_slow',80,24,.30,True,False,1)]:
 p,out,audit=build(name,w,n,th,new,filter_bad,boost);dest=D/'challengers'/name;dest.mkdir(parents=True,exist_ok=True);(dest/'seed').mkdir(exist_ok=True)
 for s,z in enumerate(out):
  a=np.array(z,dtype=DT);a=a[np.lexsort((a['trend'],a['t']))];a.tofile(dest/'seed'/f'base10512_symbol{s}.bin')
 (dest/'profile.json').write_text(json.dumps([p]));pd.DataFrame(audit,columns=['t','symbol','family','original_id','risk','score','n']).to_csv(dest/'decisions.csv',index=False)
 cut=int(pd.Timestamp('2016-01-01',tz='UTC').value//60_000_000_000);_,_,prefix=build(name,w,n,th,new,filter_bad,boost,cut);assert prefix==[x for x in audit if x[0]<cut]
 print(name,len(audit),sum(x[3]==0 for x in audit),'PREFIX_PASS',flush=True)
