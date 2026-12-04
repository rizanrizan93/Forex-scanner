"""Risk-tier allocation on existing legacy family universe. Strictly matured shadow history; native sizing unchanged. Historical family selection remains biased."""
import sys,pathlib,json,collections,heapq,itertools,hashlib,time
import numpy as np,pandas as pd
P=pathlib.Path(__file__).resolve().parent; Q=P.parent/'v7cp05';sys.path.insert(0,str(Q));import cp05_affordability_proxy as old
H=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
RISK=[.02,.03,.04,.05]
def allocate(raw,mods,mode):
 hist=collections.defaultdict(lambda:collections.deque(maxlen=48));ctx=collections.defaultdict(lambda:collections.deque(maxlen=96));pending=[];seq=0;out=[];counts=collections.Counter()
 for at,group in itertools.groupby(raw,key=lambda z:int(z[0]['t'])):
  while pending and pending[0][0]<at:
   _,_,key,context,val=heapq.heappop(pending);hist[key].append(val);ctx[context].append(val)
  for r,a in group:
   sid=int(r['symbol']);mid=int(r['trend']>>8);side=int(r['side']);m=mods[mid];base=m['Sl'];ri=m['Risk'];key=(sid,mid);context=(sid,side);h=np.array(hist[key]);c=np.array(ctx[context]);maxri=min(ri,2)
   pick=maxri;admit=True
   if len(h)>=16:
    l=np.log(np.maximum(1e-9,1+RISK[ri]*h));admit=l.mean()+l.std(ddof=1)/np.sqrt(len(l))>=0
    if admit:
     x=np.log(np.maximum(1e-9,1+RISK[maxri]*h));se=x.std(ddof=1)/np.sqrt(len(x))
     if x.mean()-.5*se<=0:pick=0
     elif x.mean()<se:pick=min(maxri,1)
   if mode=='SOFT_CONTEXT':
    if not admit and len(c)>=24 and np.mean(c)-.5*np.std(c,ddof=1)/np.sqrt(len(c))>0:admit=True;pick=0;counts['rescued']+=1
    if admit and len(c)>=24 and np.mean(c)<0:pick=min(pick,1)
   if admit:
    z=r.copy();z['trend']=(int(r['trend'])&255)+((mid*4+pick+200)<<8);out.append(z);counts['admitted']+=1;counts[f'risk{pick}']+=1;counts['reduced']+=pick<ri
   else:counts['denied']+=1
   if np.all(np.isfinite(a[base,:,0:2])):
    rr=np.expm1(a[base,:,1])/RISK[ri];seq+=1;heapq.heappush(pending,(int(np.max(a[base,:,0])),seq,key,context,float(np.min(rr))))
 return np.array(out,old.DT),dict(counts)
def main():
 start=time.time();ds=[old.data_load('eur',0),old.data_load('xau',1)];raw,mods=old.raw_build(ds);seed=P/'seed';seed.mkdir(exist_ok=True);profiles=[];aud={}
 for base,mode in [(40901,'FAMILY_RISK'),(40902,'SOFT_CONTEXT')]:
  rows,stats=allocate(raw,mods,mode);profile=json.loads((Q/'paired_profiles.json').read_text())[0];profile['Id']='CP06_'+mode;profile['Seed']['Base']=base;profile['Seed']['Modules']=[dict(Id=m*4+k+200,Sl=v['Sl'],Tp=v['Tp'],Hold=v['Hold'],Risk=k) for m,v in mods.items() for k in range(min(v['Risk'],2)+1)];profiles.append(profile)
  for sid in (0,1):rows[rows['symbol']==sid].tofile(seed/f'base{base}_symbol{sid}.bin')
  aud[mode]={'stats':stats,'hashes':{str(s):H(seed/f'base{base}_symbol{s}.bin') for s in (0,1)}};print(mode,stats,flush=True)
 (P/'profiles.json').write_text(json.dumps(profiles,indent=2)+'\n');(P/'generation.json').write_text(json.dumps({'raw':len(raw),'evaluations':len(raw)*6,'arms':aud,'elapsed':time.time()-start},indent=2)+'\n')
if __name__=='__main__':main()
