"""V7 CP04: full original 10512 formula registry, no selected family membership.
Shadow outcome availability is strictly causal; native order execution is separate.
"""
import argparse,collections,heapq,hashlib,itertools,json,math,sys,time
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
from bootstrap_ucb import DT,SHA
START=int(pd.Timestamp('2012-01-01',tz='UTC').value//60000000000)
CONTRACTS=[dict(Sl=2,Tp=4,Hold=3,Risk=0),dict(Sl=2,Tp=5,Hold=4,Risk=2)]
@njit(cache=True)
def shadows(t,o,h,l,sp,ix,side,atr,anchor,sid):
 n=len(ix);out=np.empty((n,2,2,2),np.float64)
 for q in range(n):
  i=ix[q];s=side[q]
  for k in range(2):
   tp=5. if k==0 else 8.;hold=240 if k==0 else 480;risk=.02 if k==0 else .04
   for ci in range(2):
    cost=ci+1;slip=(.00001 if sid==0 else .05)*cost;fee=(.00003 if sid==0 else .03)*cost
    out[q,k,ci,0]=-1.;out[q,k,ci,1]=0.
    if s*(o[i]-anchor[q])<=0:continue
    entry=o[i]+(sp[i] if s>0 else 0)+s*slip;a=anchor[q]+(sp[i] if s<0 else 0)
    d=max(1.25*atr[q],s*(entry-a),.00005 if sid==0 else .5);stop=entry-s*d;target=entry+s*tp*d;expiry=min(t[i]+hold,(t[i]//1440)*1440+1200)
    for j in range(i,len(t)):
     ask=sp[j] if s<0 else 0.;op=o[j]+ask;bad=(l[j] if s>0 else h[j])+ask;good=(h[j] if s>0 else l[j])+ask
     if s*(op-stop)<=0:fill=op-s*slip
     elif s*(op-target)>=0:fill=target-s*slip
     elif t[j]>=expiry:fill=op-s*slip
     elif s*(bad-stop)<=0:fill=stop-s*slip
     elif s*(good-target)>=0:fill=target-s*slip
     else:continue
     r=(s*(fill-entry)-2*fee)/(d+2*fee+slip)
     out[q,k,ci,0]=t[j]+1;out[q,k,ci,1]=math.log(max(1e-9,1+risk*r));break
 return out

def load(data,cut,sid):
 cols=['timestamp','open','high','low','close']+(['spread'] if sid else []);parts=[]
 for c in pd.read_csv(data/f'{["eur","xau"][sid]}_2012_2026.csv',usecols=cols,chunksize=200000):
  q=c[c.timestamp<cut];parts.append(q)
  if len(q)<len(c):break
 d=pd.concat(parts,ignore_index=True);d.index=pd.to_datetime(d.pop('timestamp'),utc=True).astype('datetime64[ns, UTC]');assert d.index.is_unique and d.index.is_monotonic_increasing;return d

def build(data,cut,source):
 sys.path.insert(0,str(source));import signal_generators as sg
 sg.START=int(pd.Timestamp('2011-11-01',tz='UTC').value//60000000000)
 end=int(pd.Timestamp(cut,tz='UTC').value//60000000000)
 ds=[load(data,cut,s) for s in (0,1)];registry={};groups={};rows=[];raw=0;variants=0;pair=0;unpaired=0;mod_id=0
 for sid,d in enumerate(ds):
  arrays=[];ids=[];gids=[]
  for kind,table in [('OPEN',sg.generate(d,sid,end)),('CROSS',sg.gen(d,ds[1-sid],sid,end))]:
   for key,x in sorted(table.items()):
    group=(sid,kind,key[-2],key[-3]);gid=groups.setdefault(group,len(groups))
    mid=mod_id;mod_id+=2;variants+=2
    for k in range(2):registry[mid+k+1]={'Id':mid+k+1,**CONTRACTS[k],'source':[sid,kind,*key],'group':gid}
    if not len(x):continue
    arrays.append(x);ids.extend([mid+1]*len(x));gids.extend([gid]*len(x));raw+=len(x)
  a=np.concatenate(arrays);ids=np.array(ids);gids=np.array(gids);t=d.index.asi8//60000000000;ix=np.searchsorted(t,a[:,0].astype(np.int64));assert np.all(t[ix]==a[:,0]);s=a[:,2].astype(np.int64)
  result=shadows(t,d.open.to_numpy(),d.high.to_numpy(),d.low.to_numpy(),d.spread.to_numpy() if sid else np.full(len(d),.00001),ix,s,a[:,3],a[:,4],sid)
  for j in range(len(a)):
   at=int(a[j,0]);
   for k in range(2):
    b=result[j,k];valid=np.all(b[:,0]>=0);pair+=int(valid);unpaired+=int(not valid)
    rows.append((at,sid,int(ids[j]+k),int(gids[j]),int(s[j]),float(a[j,3]),float(a[j,4]),int(max(b[:,0])) if valid else -1,float(min(b[:,1])) if valid else 0.))
  print('SHADOW',cut,sid,'raw',len(a),'pairs',2*len(a),flush=True);del a,ids,gids,result
 rows.sort(key=lambda r:(r[0],r[1],r[2]));return rows,registry,{'raw':raw,'variants':variants,'paired':pair,'unpaired':unpaired,'m1':[len(x) for x in ds]}

def select(rows):
 h=collections.defaultdict(lambda:collections.deque(maxlen=48));gh=collections.defaultdict(lambda:collections.deque(maxlen=48));daily={};pending=[];out=[];seq=0;ranked=0;warmup=0;lastday=None
 for at,g in itertools.groupby(rows,key=lambda r:r[0]):
  day=at//1440
  while pending and pending[0][0]<at:
   av,_,mid,gid,val=heapq.heappop(pending);h[mid].append(val);key=(gid,av//1440);s,n=daily.get(key,(0.,0));daily[key]=(s+val,n+1)
  if day!=lastday:
   for key in sorted([x for x in daily if x[1]<day],key=lambda x:(x[1],x[0])):
    s,n=daily.pop(key);gh[key[0]].append(s/n)
   lastday=day
  best={}
  for r in g:
   _,sid,mid,gid,side,atr,anchor,av,val=r
   a=h[mid];b=gh[gid]
   if at>=START and len(a)>=8 and len(b)>=12:
    x=np.array(a);mean=(x.sum()+12*np.mean(b))/(len(x)+12);score=mean-.5*x.std(ddof=1)/math.sqrt(len(x))
    if score>0:
     ranked+=1;key=(score,-mid)
     if sid not in best or key>best[sid][0]:best[sid]=(key,r)
   elif at<START:warmup+=1
   if av>=0:seq+=1;heapq.heappush(pending,(av,seq,mid,gid,val))
  for _,r in sorted(best.values(),key=lambda x:x[1][1]):
   at,sid,mid,gid,side,atr,anchor,av,val=r;out.append((at,0,sid,side,1+(mid<<8),atr,anchor))
 return np.array(out,DT),{'ranked':ranked,'warmup_candidate_contracts':warmup,'admitted':len(out)}

def main():
 ap=argparse.ArgumentParser();ap.add_argument('data',type=Path);ap.add_argument('out',type=Path);ap.add_argument('source',type=Path);a=ap.parse_args();start=time.time()
 full,reg,aud=build(a.data,'2019-01-01',a.source);out,sel=select(full);del full
 pre,pr,pa=build(a.data,'2015-01-01',a.source);q,ps=select(pre);del pre
 cut=int(pd.Timestamp('2015-01-01',tz='UTC').value//60000000000);assert reg==pr and out[out['t']<cut].tobytes()==q.tobytes()
 cfg=json.loads((a.data/'UNMASK_FIXED.json').read_text());cfg[0]['Id']='FORMULA288';cfg[0]['Seed']['Base']=40704;cfg[0]['Seed']['Modules']=[{k:v for k,v in m.items() if k not in ('source','group')} for m in reg.values()];(a.out/'FORMULA288.json').write_text(json.dumps(cfg,indent=2)+'\n')
 for sid in (0,1):out[out['symbol']==sid].tofile(a.out/'seed'/f'base40704_symbol{sid}.bin')
 j={'classification':'Entire frozen 10512 opening/cross formula universe, historically researched library, no selected families/admission masks. Strictly matured two-cost shadows, not native PnL. UTC-day group means.','generator_sha256':SHA(a.source/'signal_generators.py'),'full':aud,'selection':sel,'physical_prefix':pa,'prefix_selection':ps,'prefix_exact':True,'registry':reg,'tapes':{str(s):SHA(a.out/'seed'/f'base40704_symbol{s}.bin') for s in (0,1)},'elapsed':time.time()-start};(a.out/'formula_universe_audit.json').write_text(json.dumps(j,indent=2)+'\n');print('TERMINAL',aud,sel,ps,j['elapsed'],flush=True)
if __name__=='__main__':main()
