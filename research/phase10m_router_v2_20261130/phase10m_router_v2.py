"""Research-only causal pooled router. Parameters selected using 2012-15 only.
The prior phase10m_online_router.py and phase10m_regime_inputs.npz are required from the previous checkpoint.
"""
from phase10m_online_router import *
from numba import njit,prange
@njit(cache=True)
def route2(a,ft,bank,ret,ends,order,w,mi,sh,hy,cap,default,level):
 sums=np.zeros((400,5));counts=np.zeros(400,np.int64);heads=np.zeros(400,np.int64);hist=np.zeros((400,w,5));active=np.full(400,default,np.int64)
 n=len(a);r=np.empty(n);sel=np.empty(n,np.int64);keys=np.empty(n,np.int64);mod=a[:,6].astype(np.int64);reward=np.empty((n,5));p=0
 for i in range(n):
  x=ft[i];tr=0 if x[0]<-.7 else 2 if x[0]>.7 else 1;vo=0 if x[3]<.8 else 2 if x[3]>1.25 else 1;ef=int(x[2]>.35);keys[i]=11+int(a[i,1])*180+mod[i]*18+tr*6+vo*2+ef
  while p<n and ends[order[p]]<a[i,0]*60:
   j=order[p]
   if j>=i:raise ValueError('future outcome')
   for k in (0,mod[j],keys[j]):
    pos=heads[k]
    for b in range(5):
     if counts[k]==w:sums[k,b]-=hist[k,pos,b]
     hist[k,pos,b]=reward[j,b];sums[k,b]+=reward[j,b]
    counts[k]=min(w,counts[k]+1);heads[k]=(pos+1)%w
   p+=1
  m=mod[i];key=keys[i] if level==2 else m if level==1 else 0;prev=active[key];best=prev;bv=-1e30;pv=-1e30
  if counts[key]>=mi:
   for b in range(5):
    prior=sums[m,b]/max(1,counts[m]) if level==2 else sums[0,b]/max(1,counts[0]);v=(sums[key,b]+sh*prior)/(counts[key]+sh)
    if b==default:v+=hy*.25
    if b==prev:pv=v
    if v>bv:bv=v;best=b
   if bv<=pv+hy:best=prev
  active[key]=best;sel[i]=best;r[i]=min(cap,bank[best,i])
  for b in range(5):
   rr=min(cap,bank[b,i]);s=0.
   for sc in range(4):s+=np.log1p(max(-.5,min(.5,rr*ret[i,sc])))
   reward[i,b]=s/4
 return r,sel
@njit(parallel=True,cache=True)
def screen(a,e,ft,bank,ret,ends,order,cfg,guards):
 out=np.empty((len(cfg),8,4))
 for j in prange(len(cfg)):
  w,mi,sh,hy,ca,de,le,gu=cfg[j];r,_=route2(a,ft,bank,ret,ends,order,int(w),int(mi),sh,hy,ca,int(de),int(le));g,f,b=guards[int(gu)]
  for sc in range(4):
   out[j,sc]=sim(a,e,r,g,f,b,START,SPLIT,sc);out[j,sc+4]=sim(a,e,r,g,f,b,START,FOLD,sc)
 return out

def main():
 set_num_threads(2);z=np.load(R/'phase10m_regime_inputs.npz');a,e,ft=z['a'],z['e'],z['features'];bank=np.vstack([risk_bank(a,e,ft),np.zeros(len(a))]);ret=np.where(e[:,:,11]>0,e[:,:,9],e[:,:,1])/np.maximum(e[:,:,4],1e-9);ends=e[:,:,0].max(1);order=np.lexsort((np.arange(len(a)),ends));guards=np.array([[.32,.25,.05],[.32,.25,.1],[.35,.35,.075]])
 import itertools
 cfg=np.array(list(itertools.product([16,64,128],[4,16],[0,16],[0,.001],[.04,.05],[0,1],[0,1,2],range(3))),dtype=float);train=screen(a,e,ft,bank,ret,ends,order,cfg,guards);ok=(train[:,:,0].min(1)>100)&(train[:,:,1].max(1)<55)&(train[:,:4,2].min(1)>200);print('SCREEN',len(cfg),int(ok.sum()),flush=True);rank=np.where(ok,train[:,:4,0].min(1)*np.sqrt(train[:,4:,0].min(1)/100),-1);picks=[];seen=set()
 for label,score in [('ROBUST',rank),('GROWTH',np.where(ok,train[:,2,0],-1)),('CAP4',np.where(cfg[:,4]==.04,rank,-1))]:
  for j in np.argsort(score)[::-1]:
   if score[j]<0:break
   w,mi,sh,hy,ca,de,le,gu=cfg[j];r,c=route2(a,ft,bank,ret,ends,order,int(w),int(mi),sh,hy,ca,int(de),int(le));key=r.tobytes()
   if key in seen:continue
   seen.add(key);bid=9600+len(picks);guard=guards[int(gu)];full=[list(sim(a,e,r,*guard,START,END,s)) for s in range(4)];late=[list(sim(a,e,r,*guard,SPLIT,END,s)) for s in range(4)];p,tapes=export(a,r,bid);p['Id']=f'ROUTER_V2_{bid}';p['Seed'].update(GuardStart=float(guard[0]),GuardFactor=float(guard[1]),EntrySizingBuffer=float(guard[2]))
   for sc in ['a1','a2','b1','b2']:(R/'native_runs'/f'online_{bid}_{sc}'/'profiles.json').write_text(json.dumps([p],indent=2))
   checks=[]
   for d in ['2014-01-01','2016-01-01','2017-01-01','2018-01-01']:
    n=int((a[:,0]<T(d)).sum());ep=e[:n].copy();mask=ep[:,:,0].max(1)>=T(d)*60;ep[mask,:,0]=T(d)*60+99999;ep[mask,:,1:]=9999;bp=np.vstack([risk_bank(a[:n],ep,ft[:n]),np.zeros(n)]);en=ep[:,:,0].max(1);rr=np.where(ep[:,:,11]>0,ep[:,:,9],ep[:,:,1])/np.maximum(ep[:,:,4],1e-9);rp,cp=route2(a[:n],ft[:n],bp,rr,en,np.lexsort((np.arange(n),en)),int(w),int(mi),sh,hy,ca,int(de),int(le));assert np.array_equal(rp,r[:n]) and np.array_equal(cp,c[:n]);checks.append([d,n,True])
   row=dict(id=bid,label=label,config=cfg[j].tolist(),guard=guard.tolist(),train=train[j].tolist(),full=full,late=late,choices=np.bincount(c,minlength=5).tolist(),prefix=checks,profile=p,tapes=tapes);picks.append(row);print('PICK',bid,label,full,late,flush=True);break
 np.savez_compressed(R/'router_v2_grid.npz',cfg=cfg,train=train);(R/'router_v2_results.json').write_text(json.dumps(dict(classification='CAUSAL_SYNTHETIC_M1_SCREEN_NOT_NATIVE',configs=len(cfg),eligible=int(ok.sum()),parameter_order=['window','minobs','shrink','hyst','cap','default','level','guard'],picks=picks,limitations=['historically selected tapes and policy bank; not independent OOS','proxy marks not native fills','9301 retrospective policy included as selectable arm']),indent=2))
if __name__=='__main__':main()
