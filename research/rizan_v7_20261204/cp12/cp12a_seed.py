#!/usr/bin/env python3
"""CP12A historical family diagnostic: fixed contracts vs past-only negative evidence veto."""
import json,hashlib,gzip,sys,collections,heapq,shutil
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'legacy/freeze10512'))
from signal_generators import generate,gen
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);assert DT.itemsize==40
sha=lambda b:hashlib.sha256(b).hexdigest()
END=int(pd.Timestamp('2019-01-01',tz='UTC').value//60_000_000_000)
L=json.loads((R/'legacy/freeze10512/FREEZE_LOCK.json').read_text())
base=json.loads((R/'legacy/native_runs/asia_refine_b1/profiles.json').read_text())[0]['Seed']['Modules']
mods={m['Id']:m for m in base if m['Id'] in L['base_modules']}
mods.update({k:dict(Id=k,Sl=2,Tp=5,Hold=4,Risk=2) for k in range(10,17)})
@njit(cache=True)
def shadow(t,o,h,l,sp,i,side,atr,anchor,sid,sl,tp,hold,cost):
 slip=(.00001 if sid==0 else .05)*cost; fee=(.00003 if sid==0 else .03)*cost
 spread=sp[i]*cost; entry=o[i]+(spread if side>0 else 0)+side*slip
 dist=max(sl*atr,side*(entry-anchor-(spread if side<0 else 0)),.00005 if sid==0 else .5)
 stop=entry-side*dist; target=entry+side*tp*dist; end=min(t[i]+hold,t[i]//1440*1440+1200)
 for j in range(i,len(t)):
  spr=sp[j]*cost; op=o[j]+(spr if side<0 else 0); bad=l[j] if side>0 else h[j]+spr; good=h[j] if side>0 else l[j]+spr
  if side*(op-stop)<=0: fill=op-side*slip
  elif side*(op-target)>=0: fill=target-side*slip
  elif t[j]>=end: fill=op-side*slip
  elif side*(bad-stop)<=0: fill=stop-side*slip
  elif side*(good-target)>=0: fill=target-side*slip
  else: continue
  roll=entry*.00030*(t[j]//1440-t[i]//1440)*cost if sid==1 else 0.
  return t[j]+1,(side*(fill-entry)-2*fee-roll)/(dist+2*fee+slip)
 return 9223372036854775807,0.

def select(q,d,sid):
 t=d.index.asi8//60_000_000_000; sp=d.spread.to_numpy() if sid else np.full(len(d),.00001)
 o,h,l=(d[k].to_numpy() for k in ['open','high','low']); hist=collections.defaultdict(lambda:collections.deque(maxlen=32)); pending=[]; keep=np.ones(len(q),bool); blocked=collections.Counter(); total=collections.Counter(); settled=0
 for z,x in enumerate(q):
  at=int(x['t']); m=int(x['trend'])>>8; total[m]+=1
  while pending and pending[0][0]<at:
   _,_,f,r=heapq.heappop(pending);hist[f].append(r);settled+=1
  a=np.array(hist[m]); n=len(a)
  if n>=16 and a.mean()+1.645*a.std(ddof=1)/np.sqrt(n)<0:keep[z]=False;blocked[m]+=1
  i=np.searchsorted(t,at); assert i<len(t) and t[i]==at,(sid,at)
  cfg=mods[m]; sl={1:.75,2:1.25}[cfg['Sl']]; tp={4:5.,5:8.}[cfg['Tp']]; hold={3:240,4:480}[cfg['Hold']]
  a,r=shadow(t,o,h,l,sp,i,int(x['side']),float(x['atr']),float(x['anchor']),sid,sl,tp,hold,1)
  b,s=shadow(t,o,h,l,sp,i,int(x['side']),float(x['atr']),float(x['anchor']),sid,sl,tp,hold,2)
  heapq.heappush(pending,(max(a,b),z,m,min(r,s)))
 return q[keep],dict(total=len(q),selected=int(keep.sum()),blocked=len(q)-int(keep.sum()),settled=settled,family_total=dict(total),family_blocked=dict(blocked))

def main():
 ds=[]
 for sid,name in enumerate(['eur','xau']):
  cols=['timestamp','open','high','low','close']+(['spread'] if sid else [])
  d=pd.read_csv(R/'prefix'/f'{name}_2012_2026.csv',usecols=cols,parse_dates=['timestamp'],date_format='ISO8601').set_index('timestamp');assert d.index.is_monotonic_increasing and d.index.is_unique;ds.append(d)
 audit={}
 for sid in (0,1):
  d=ds[sid]; raw=np.frombuffer(gzip.decompress((R/'legacy/native_seed'/f'base8400_symbol{sid}.bin.gz').read_bytes()),DT);old=raw[np.isin(raw['trend']>>8,L['base_modules'])];assert sha(old.tobytes())==L['base'][str(sid)]['sha256'];parts=[old.copy()];fam={}
  op=generate(d,sid,END); cr=gen(d,ds[1-sid],sid,END)
  for mod,desc in L['extra'].items():
   if desc['symbol']!=sid:continue
   x=(op if desc['kind']=='open' else cr)[tuple(desc['key'])];q=np.zeros(len(x),DT);q['t']=x[:,0];q['symbol']=sid;q['side']=x[:,2];q['trend']=1+(int(mod)<<8);q['atr']=x[:,3];q['anchor']=x[:,4];assert sha(q.tobytes())==desc['sha256'],(mod,len(q),sha(q.tobytes()));parts.append(q);fam[mod]=len(q)
  q=np.concatenate(parts);q=q[np.lexsort((q['trend'],q['t']))];q=q[q['t']<END];q['idx']=0
  v,a=select(q,d,sid);audit[str(sid)]={'recovered_base_rows':len(old),'exact_raw_family_rows':fam,'selection':a,'fixed_sha256':sha(q.tobytes()),'persist_sha256':sha(v.tobytes())};print('AUDIT',sid,audit[str(sid)],flush=True)
  for name,basecode,records in [('FIXED',41230,q),('PERSIST',41231,v)]:
   p=R/'cp12a'/name; (p/'seed').mkdir(parents=True,exist_ok=True);records.tofile(p/'seed'/f'base{basecode}_symbol{sid}.bin');cfg=json.loads((R/'recovered_profile/V4_FROZEN_PROFILE.json').read_text());cfg[0]['Id']=name;cfg[0]['EndYear']=2018;cfg[0]['Seed'].update(Base=basecode,SeedOnly=True,HandoffEquity=1e12,Modules=list(mods.values()));(p/'profile.json').write_text(json.dumps(cfg,indent=2)+'\n');shutil.copy2(R/'recovered_profile/seed/gate_D1_756.txt',p/'seed/gate_D1_756.txt')
  del op,cr,q,v,parts
 (R/'cp12a/source_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
if __name__=='__main__':main()
