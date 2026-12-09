import sys,json,hashlib,collections,heapq,copy
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
sys.path.insert(0,'/mnt/data/cp129_oct_source');import cp17_source as m
P=Path(__file__).parent; I=Path('/mnt/data/recovered_oct'); END=int(pd.Timestamp('2026-10-09T21:59Z').timestamp()/60)
base=json.loads(Path('/mnt/data/rizan_sources/research/rizan_v7_20261204/cp17/source15/profile.json').read_text());orig={x['Id']:x for x in base[0]['Seed']['Modules']};geom={2:(1,5,4),6:(1,5,4),10:(2,4,3),11:(2,4,3),12:(2,3,3),14:(2,4,3),16:(2,4,3)}
lock=json.loads(Path('/mnt/data/10512/recovery/research/phase10m_10512_permanent_freeze/FREEZE_LOCK.json').read_text());ds=[]
for sid,name in enumerate(['eur','xau']):
 d=pd.read_csv(I/f'{name}_2012_2026.csv',usecols=['timestamp','open','high','low','close']+(['spread'] if sid else []),parse_dates=['timestamp'],date_format='ISO8601').set_index('timestamp');ds.append(d);print('LOADED',name,len(d),flush=True)
for sid,d in enumerate(ds):
 ids=[k for k in m.KEYS if (k in (4,8))==bool(sid)];raw=m.raw_legacy(d,END,[m.KEYS[k] for k in ids]);parts=[m.pack(d,raw[m.KEYS[k]],sid,k,False) for k in ids];parts.append(m.family1(d,END) if sid else m.pack(d,m.asia9(d,END),sid,9,False));op=m.opengenerate(d,sid,END);cr=m.crossgenerate(d,ds[1-sid],sid,END)
 for k,desc in lock['extra'].items():
  if desc['symbol']!=sid:continue
  x=(op if desc['kind']=='open' else cr)[tuple(desc['key'])];q=np.zeros(len(x),m.DT);q['t']=x[:,0];q['symbol']=sid;q['side']=x[:,2];q['trend']=1+(int(k)<<8);q['atr']=x[:,3];q['anchor']=x[:,4];parts.append(q)
 q=np.concatenate(parts);q=q[np.lexsort((q['trend'],q['t']))];q.tofile(P/f'raw{sid}.bin');print('RAW',sid,len(q),dict(collections.Counter(q['trend']>>8)),flush=True);del op,cr,raw,parts
s=Path('/mnt/data/rizan_sources/research/rizan_v7_20261204/cp12/cp12a_seed.py').read_text();block=s[s.index('@njit(cache=True)\ndef shadow('):s.index('\ndef select(')].replace('@njit(cache=True)','@njit(cache=False)');exec(compile(block,'cp12a_seed.py','exec'))
risks=np.array([.02,.03,.04,.05]);audit={}
for arm in ['cp17','cp117']:
 cfg=copy.deepcopy(base);bank=copy.deepcopy(orig)
 if arm=='cp117':
  for k,(sl,tp,hold) in geom.items():bank[k].update(Sl=sl,Tp=tp,Hold=hold)
 out=P/arm;seed=out/'seed';seed.mkdir(parents=True,exist_ok=True);audit[arm]={};cfg[0]['Id']=f'CP130_{arm}_raw_oct_seed_only';cfg[0]['Seed'].update(SeedOnly=True,HandoffGate='off',Modules=[dict(x,Id=1000+10*k+r,Risk=r) for k,x in bank.items() for r in range(x['Risk']+1)]);(out/'profile.json').write_text(json.dumps(cfg,indent=2)+'\n');(out/'macro_off.json').write_text('[]\n')
 for sid,d in enumerate(ds):
  q=np.fromfile(P/f'raw{sid}.bin',m.DT);t=d.index.asi8//60_000_000_000;o,h,l=[d[k].to_numpy() for k in ('open','high','low')];sp=d.spread.to_numpy() if sid else np.full(len(d),.00001);hist=collections.defaultdict(lambda:collections.deque(maxlen=32));pending=[];z=q.copy();keep=np.ones(len(q),bool)
  for i,x in enumerate(q):
   at=int(x['t']);f=int(x['trend'])>>8;c=bank[f];r=c['Risk']
   while pending and pending[0][0]<at:
    _,_,ff,a,b=heapq.heappop(pending);hist[ff].append((a,b))
   v=np.array(hist[f]);n=len(v)
   if n>=16:
    def score(k):
     w=1+risks[k]*v;return np.log(w).mean(axis=0).min() if np.all(w>0) else -np.inf
    r=int(np.argmax([score(k) for k in range(r+1)]))
   if n==32 and r==0:
    w=1+risks[0]*v
    if np.all(w>0):
     a=np.log(w);upper=a.mean(axis=0)+2*a.std(axis=0,ddof=1)/np.sqrt(n)
     if upper[1]<0 and a[:,0].mean()<=0:keep[i]=False
   z['trend'][i]=((1000+10*f+r)<<8)|(int(x['trend'])&255);j=np.searchsorted(t,at);assert j<len(t) and t[j]==at
   sl=[.35,.75,1.25][c['Sl']];tp=[1.5,2,3,4,5,8][c['Tp']];hold=[30,60,120,240,480][c['Hold']]
   a,r1=shadow(t,o,h,l,sp,j,int(x['side']),float(x['atr']),float(x['anchor']),sid,sl,tp,hold,1);b,r2=shadow(t,o,h,l,sp,j,int(x['side']),float(x['atr']),float(x['anchor']),sid,sl,tp,hold,2);heapq.heappush(pending,(max(a,b),i,f,float(r1),float(r2)))
  p=seed/f'base40057_symbol{sid}.bin';z[keep].tofile(p);audit[arm][sid]={'raw':len(q),'retained':int(keep.sum()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()};print('PREP',arm,sid,audit[arm][sid],flush=True)
(P/'prepare_audit.json').write_text(json.dumps(audit,indent=2))
