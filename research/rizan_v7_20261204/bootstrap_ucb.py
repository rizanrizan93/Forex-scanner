"""V7 CP02 diagnostic: fixed V4 unmasked family contracts; past-matured negative evidence only.
No historical admission vectors read; archived base8400 membership is not independently causal.
Proxy shadows use stop-first OHLC, not native fills. Native replay validates the generated tape.
"""
import argparse,collections,heapq,hashlib,json,time
from pathlib import Path
import numpy as np,pandas as pd
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')])
SL=[.35,.75,1.25];TP=[1.5,2,3,4,5,8];HOLD=[30,60,120,240,480];RISK=[.02,.03,.04,.05]
P=Path(__file__).resolve().parent
SHA=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def shadow(t,o,h,l,sp,i,side,atr,anchor,mod,sid,cost):
 slip=(.00001 if sid==0 else .05)*cost;fee=(.00003 if sid==0 else .03)*cost
 entry=o[i]+(sp[i] if side>0 else 0)+side*slip
 a=anchor+(sp[i] if side<0 else 0)
 if side*(o[i]-anchor)<=0:return None
 d=max(SL[mod['Sl']]*atr,side*(entry-a),.00005 if sid==0 else .5)
 stop=entry-side*d;target=entry+side*TP[mod['Tp']]*d
 expiry=min(t[i]+HOLD[mod['Hold']],t[i]//1440*1440+1200)
 j=i
 while j<len(t):
  ask=sp[j] if side<0 else 0;op=o[j]+ask;bad=(l[j] if side>0 else h[j])+ask;good=(h[j] if side>0 else l[j])+ask
  if side*(op-stop)<=0:fill=op-side*slip
  elif side*(op-target)>=0:fill=target-side*slip
  elif t[j]>=expiry:fill=op-side*slip
  elif side*(bad-stop)<=0:fill=stop-side*slip
  elif side*(good-target)>=0:fill=target-side*slip
  else:j+=1;continue
  r=(side*(fill-entry)-2*fee)/(d+2*fee+slip)
  return int(t[j])+1,float(np.log(max(1e-9,1+RISK[mod['Risk']]*r)))
 return None

def load(path,cut,sid):
 cols=['timestamp','open','high','low']+(['spread'] if sid else [])
 parts=[]
 for df in pd.read_csv(path,usecols=cols,chunksize=200000):
  q=df[df.timestamp<cut];parts.append(q)
  if len(q)<len(df):break
 df=pd.concat(parts,ignore_index=True);t=pd.to_datetime(df.timestamp,utc=True).astype('datetime64[ns, UTC]').array.asi8//60000000000
 assert np.all(t[1:]>t[:-1]);return t,df.open.to_numpy(),df.high.to_numpy(),df.low.to_numpy(),(df.spread.to_numpy() if sid else np.full(len(df),.00001))

def generate(data,cut,profile):
 mods={m['Id']:m for m in profile[0]['Seed']['Modules']};rows=[];audit={}
 cutoff=int(pd.Timestamp(cut,tz='UTC').value//60000000000)
 for sid,name in enumerate(['eur','xau']):
  t,o,h,l,sp=load(data/f'{name}_2012_2026.csv',cut,sid)
  raw=np.fromfile(data/f'seed/base40634_symbol{sid}.bin',DT);raw=raw[raw['t']<cutoff]
  ix=np.searchsorted(t,raw['t']);assert np.all(ix<len(t)) and np.all(t[ix]==raw['t']);unpaired=0
  for i,r in zip(ix,raw):
   m=int(r['trend']>>8);args=(t,o,h,l,sp,int(i),int(r['side']),float(r['atr']),float(r['anchor']),mods[m],sid)
   a=shadow(*args,1);b=shadow(*args,2);pair=(max(a[0],b[0]),min(a[1],b[1])) if a is not None and b is not None else None
   unpaired+=pair is None;rows.append((r.copy(),pair))
  audit[name]={'rows':len(raw),'paired':len(raw)-unpaired,'unpaired':unpaired,'m1':len(t)};del t,o,h,l,sp
 rows.sort(key=lambda x:(x[0]['t'],x[0]['symbol'],x[0]['trend']));return rows,audit

def select(rows,k):
 hist=collections.defaultdict(lambda:collections.deque(maxlen=48));pending=[];out=[];counts=collections.Counter();denied=collections.Counter();seq=0
 for r,pair in rows:
  at=int(r['t']);key=(int(r['symbol']),int(r['trend']>>8))
  while pending and pending[0][0]<at:
   _,_,f,v=heapq.heappop(pending);hist[f].append(v)
  h=hist[key];counts[key]+=1
  if len(h)>=16:
   a=np.array(h);score=a.mean()+k*a.std(ddof=1)/np.sqrt(len(a))
   if score<0:denied[key]+=1
   else:out.append(r.copy())
  else:out.append(r.copy())
  if pair is not None:
   seq+=1;heapq.heappush(pending,(pair[0],seq,key,pair[1]))
 return np.array(out,DT),{'raw':len(rows),'admitted':len(out),'denied':sum(denied.values()),'families':{str(x):{'raw':n,'denied':denied[x]} for x,n in counts.items()}}

def main():
 p=argparse.ArgumentParser();p.add_argument('data',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(exist_ok=True);(a.out/'seed').mkdir(exist_ok=True);profile=json.loads((a.data/'UNMASK_FIXED.json').read_text());start=time.time()
 full,fa=generate(a.data,'2019-01-01',profile);pre,pa=generate(a.data,'2015-01-01',profile);cut=int(pd.Timestamp('2015-01-01',tz='UTC').value//60000000000);aud={}
 for base,k in [(40701,.5),(40702,1.)]:
  name=f'UCB{int(k*10):02}';out,summary=select(full,k);q,_=select(pre,k);assert out[out['t']<cut].tobytes()==q.tobytes(),name
  cfg=json.loads(json.dumps(profile));cfg[0]['Id']=name;cfg[0]['Seed']['Base']=base;(a.out/f'{name}.json').write_text(json.dumps(cfg,indent=2)+'\n')
  for sid in (0,1):out[out['symbol']==sid].tofile(a.out/'seed'/f'base{base}_symbol{sid}.bin')
  aud[name]={**summary,'physical_input_prefix_2015_exact':True,'prefix_admitted':len(q),'tape_sha256':{str(s):SHA(a.out/'seed'/f'base{base}_symbol{s}.bin') for s in (0,1)}};print(name,aud[name],flush=True)
 (a.out/'bootstrap_ucb_audit.json').write_text(json.dumps({'classification':'Causal admission on historically selected raw source membership; shadow approximations, not native PnL; no independent OOS','full':fa,'prefix':pa,'arms':aud,'elapsed':time.time()-start},indent=2)+'\n')
if __name__=='__main__':main()
