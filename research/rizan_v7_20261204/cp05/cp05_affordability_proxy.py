"""Research CP05: paired-contract matured shadow gate, no risk tier uplift.
Offline tape selection, actual equity sizing remains in native SeedController.
Historical membership of base8400 is not independently prospective.
"""
import collections,heapq,gzip,hashlib,json,math,sys,time,itertools
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
P=Path(__file__).resolve().parent; D=P/'phase'; S=P.parent/'v7legacy'; O=P/'prefix';O.mkdir(exist_ok=True);(O/'seed').mkdir(exist_ok=True)
sys.path.insert(0,str(S/'freeze10512'));import signal_generators as sg
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')])
L=json.loads((S/'freeze10512/FREEZE_LOCK.json').read_text());cut=pd.Timestamp('2019-01-01',tz='UTC');end=int(cut.value//60000000000)
sha=lambda b:hashlib.sha256(b).hexdigest()
SL=np.array([.35,.75,1.25]);TP=np.array([1.5,2.,3.,4.,5.,8.]);HOLD=np.array([30,60,120,240,480]);RISK=np.array([.02,.03,.04,.05])
@njit(cache=True)
def evaluate(t,o,h,l,sp,ix,side,atr,anchor,stops,tp,hold,risk,sid):
 n=len(ix);res=np.full((n,3,2,3),np.nan)
 for q in range(n):
  i=ix[q];s=side[q];sl0=stops[q]
  for k in range(3):
   for ci in range(2):
    cost=ci+1;slip=(.00001 if sid==0 else .05)*cost;fee=(.00003 if sid==0 else .03)*cost
    entry=o[i]+(sp[i] if s>0 else 0)+s*slip;anc=anchor[q]+(sp[i] if s<0 else 0)
    if s*(o[i]-anchor[q])<=0:continue
    d=max(SL[k]*atr[q],s*(entry-anc),.00005 if sid==0 else .5);stop=entry-s*d;target=entry+s*tp[q]*d;expiry=min(t[i]+hold[q],t[i]//1440*1440+1200)
    per=d+2*fee+slip;unit=1000. if sid==0 else 1.;entrycost=sp[i]+slip+fee
    # diagnostic capital needed for min volume: native risk/margin sizing formula, prior profile reserve 5%.
    min_eq=max(unit*(per+risk[q]*entrycost)/(risk[q]*.95),unit*(entry/200.+.5*entrycost)/(.5*.95))
    res[q,k,ci,2]=min_eq
    if (tp[q]*d-2*fee-slip)/per<.8:continue
    for j in range(i,len(t)):
     ask=sp[j] if s<0 else 0.;op=o[j]+ask;bad=(l[j] if s>0 else h[j])+ask;good=(h[j] if s>0 else l[j])+ask
     if s*(op-stop)<=0:fill=op-s*slip
     elif s*(op-target)>=0:fill=target-s*slip
     elif t[j]>=expiry:fill=op-s*slip
     elif s*(bad-stop)<=0:fill=stop-s*slip
     elif s*(good-target)>=0:fill=target-s*slip
     else:continue
     res[q,k,ci,0]=t[j]+1;res[q,k,ci,1]=math.log(max(1e-9,1+risk[q]*(s*(fill-entry)-2*fee)/per));break
 return res

def data_load(name,sid):
 f=D/f'{name}_2012_2026.csv';assert sha(f.read_bytes())==L['inputs'][f.name]['sha256'];cols=['timestamp','open','high','low','close']+(['spread'] if sid else []);d=pd.read_csv(f,usecols=cols);d.index=pd.to_datetime(d.pop('timestamp'),utc=True);return d[d.index<cut].copy()

def physical_prefix():
 for name in ['xau_2012_2026.csv','eur_2012_2026.csv','BTCUSD_M1.csv']:
  with (D/name).open('rb') as f,(O/name).open('wb') as g:
   g.write(f.readline());n=0
   for line in f:
    if line[:10]>=b'2019-01-01':break
    g.write(line);n+=1
  print('PHYSICAL_PREFIX',name,n,hashlib.file_digest((O/name).open('rb'),'sha256').hexdigest(),flush=True)

def raw_build(ds,physical=False):
 raw=[];mods={m['Id']:m for m in json.loads((S/'native_runs/asia_refine_b1/profiles.json').read_text())[0]['Seed']['Modules'] if m['Id'] in L['base_modules']};mods.update({k:dict(Id=k,Sl=2,Tp=5,Hold=4,Risk=2) for k in range(10,17)})
 for sid,d in enumerate(ds):
  q=np.frombuffer(gzip.decompress((S/f'native_seed/base8400_symbol{sid}.bin.gz').read_bytes()),DT);q=q[np.isin(q['trend']>>8,L['base_modules'])];assert sha(q.tobytes())==L['base'][str(sid)]['sha256'];q=q[q['t']<end] if physical else q;parts=[q]
  op=sg.generate(d,sid,end);cr=sg.gen(d,ds[1-sid],sid,end)
  for k,v in L['extra'].items():
   if v['symbol']!=sid:continue
   b=(op if v['kind']=='open' else cr)[tuple(v['key'])];r=np.zeros(len(b),DT);r['t']=b[:,0];r['symbol']=sid;r['side']=b[:,2];r['trend']=1+(int(k)<<8);r['atr']=b[:,3];r['anchor']=b[:,4];assert physical or (len(r)==v['rows'] and sha(r.tobytes())==v['sha256']),(k,len(r),sha(r.tobytes()),v['sha256']);parts.append(r)
  q=np.concatenate(parts);q=q[np.lexsort((q['trend'],q['t']))];t=d.index.asi8//60000000000;ix=np.searchsorted(t,q['t']);assert np.all(t[ix]==q['t']);mm=[mods[int(r['trend']>>8)] for r in q]
  rr=evaluate(t,d.open.to_numpy(),d.high.to_numpy(),d.low.to_numpy(),d.spread.to_numpy() if sid else np.full(len(d),.00001),ix,q['side'],q['atr'],q['anchor'],np.array([m['Sl'] for m in mm]),np.array([TP[m['Tp']] for m in mm]),np.array([HOLD[m['Hold']] for m in mm]),np.array([RISK[m['Risk']] for m in mm]),sid)
  for r,x in zip(q,rr):raw.append((r.copy(),x.copy()))
  print('RAW_VERIFIED',sid,len(q),sha(q.tobytes()),flush=True)
 raw.sort(key=lambda x:(int(x[0]['t']),int(x[0]['symbol']),int(x[0]['trend'])));return raw,mods

def choose(raw,mods,alt):
 hist=collections.defaultdict(lambda:collections.deque(maxlen=48));diff=collections.defaultdict(lambda:collections.deque(maxlen=48));pending=[];out=[];seq=0;stats=collections.Counter();byyear=collections.Counter()
 for r,a in raw:
  at=int(r['t']);sid=int(r['symbol']);mid=int(r['trend']>>8);key=(sid,mid);base=mods[mid]['Sl']
  while pending and pending[0][0]<at:
   _,_,f,k,v,d=heapq.heappop(pending);hist[f,k].append(v)
   if d is not None:diff[f,k].append(d)
  h=hist[key,base];allowed=len(h)<16 or np.mean(h)+np.std(h,ddof=1)/math.sqrt(len(h))>=0
  pick=base
  if alt and allowed:
   eligible=[]
   for k in range(base):
    x=diff[key,k];h2=hist[key,k];cap=np.nanmax(a[k,:,2]);orig=np.nanmax(a[base,:,2]);
    # comparison needs paired outcomes already matured; no future fill/result in selection.
    if len(x)>=16 and len(h2)>=16 and np.isfinite(cap) and np.isfinite(orig) and cap<.95*orig:
     mean=np.mean(x);se=np.std(x,ddof=1)/math.sqrt(len(x));s=np.mean(h2)
     if mean-.5*se>0 and s>0:eligible.append((mean-.5*se,k))
   if eligible:pick=max(eligible)[1];stats['alternative_selected']+=1
  if allowed:
   z=r.copy();z['trend']=(int(r['trend'])&255)+((mid*3+pick+100)<<8);out.append(z);stats['admitted']+=1;byyear[int(pd.Timestamp(at*60,unit='s',tz='UTC').year)]+=1
  else:stats['denied']+=1
  for k in range(base+1):
   if np.all(np.isfinite(a[k,:,0:2])):
    v=float(np.min(a[k,:,1]));avail=int(np.max(a[k,:,0]));d=None
    if k!=base and np.all(np.isfinite(a[base,:,0:2])):avail=max(avail,int(np.max(a[base,:,0])));d=float(np.min(a[k,:,1]-a[base,:,1]))
    seq+=1;heapq.heappush(pending,(avail,seq,key,k,v,d))
 return np.array(out,DT),dict(stats),dict(byyear)

def main():
 start=time.time();physical_prefix();ds=[data_load('eur',0),data_load('xau',1)];raw,mods=raw_build(ds);print('GENERATED',len(raw),flush=True);audit={'raw':len(raw),'classification':'Exact raw base/extra hashes from Frozen 10512; legacy family membership historically selected; offline shadow selector; not dynamic equity selection. Paired native profiles derive from hash-verified V4 parent with SeedOnly and no handoff; same original risk tiers. Native sizing remains authoritative.','arms':{}}
 for baseid,arm,alt in [(40801,'CP05_UCB_ORIGINAL_GUARD',False),(40802,'CP05_PAIRED_STOP_EFFICIENCY',True)]:
  rows,stats,years=choose(raw,mods,alt);cfg=json.loads((P/'recovered_profile/V4_FROZEN_PROFILE.json').read_text());p=cfg[0];p['Id']=arm;p['EndYear']=2018;p['Seed'].update(Base=baseid,SeedOnly=True,HandoffEquity=1e12,HandoffGate='off');p['Seed']['Modules']=[dict(Id=m*3+k+100,Sl=k,Tp=v['Tp'],Hold=v['Hold'],Risk=v['Risk']) for m,v in mods.items() for k in range(v['Sl']+1)];(O/f'{arm}.json').write_text(json.dumps(cfg,indent=2)+'\n')
  for sid in (0,1):rows[rows['symbol']==sid].tofile(O/'seed'/f'base{baseid}_symbol{sid}.bin')
  audit['arms'][arm]={'stats':stats,'annual_admission':years,'tapes':{str(s):sha((O/'seed'/f'base{baseid}_symbol{s}.bin').read_bytes()) for s in (0,1)}};print(arm,stats,flush=True)
 (P/'paired_profiles.json').write_text(json.dumps([json.loads((O/f'{a}.json').read_text())[0] for a in audit['arms']],indent=2)+'\n');(O/'cp05_generation_audit.json').write_text(json.dumps(audit,indent=2)+'\n');print('DONE',time.time()-start,flush=True)
if __name__=='__main__':main()
