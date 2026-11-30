"""Broad retrospective validation for all path-aware training-eligible configurations."""
import json,time,hashlib
import numpy as np
from numba import njit,prange
from profit_path_stress_20261130 import R,O,sim,p,START,SPLIT,MID,DT
@njit(parallel=True,cache=True)
def validate(a,idx):
    r=np.zeros((len(idx),24),np.float64)
    for j in prange(len(idx)):
        i=idx[j];code=i//12;v=i%12;g=[1,3,5,6][v//3];buf=(v%3)*.025;guard=p.GUARDS[g,0];factor=p.GUARDS[g,1]
        for sc in range(4):
            x=sim(a,code,guard,factor,4,SPLIT,MID,sc,buf);y=sim(a,code,guard,factor,4,START,MID,sc,buf)
            off=sc*6;r[j,off]=x[0];r[j,off+1]=x[1];r[j,off+2]=x[2];r[j,off+3]=y[0];r[j,off+4]=y[1];r[j,off+5]=y[2]
    return r

def main():
    a=np.load(O/'events.npy');r=np.load(O/'grid.npy',mmap_mode='r');score=np.min(r[:,::3],axis=1);dd=np.max(r[:,1::3],axis=1);n=np.min(r[:,2::3],axis=1);ids=np.flatnonzero((dd<55)&(n>=30)&(score>100));np.save(O/'broad_ids.npy',ids);out=np.lib.format.open_memmap(O/'broad_validation.npy',mode='w+',shape=(len(ids),24),dtype='float64');st=time.monotonic()
    for lo in range(0,len(ids),8192):
        hi=min(lo+8192,len(ids));out[lo:hi]=validate(a,ids[lo:hi]);out.flush();(O/'broad_progress.json').write_text(json.dumps(dict(completed=hi,total=len(ids),scenario_evaluations=8*hi)))
        if lo%65536==0 or hi==len(ids):print('PATH_BROAD',hi,len(ids),round(time.monotonic()-st,1),flush=True)
    v=np.asarray(out);minval=np.min(v[:,::6],axis=1);maxdd=np.maximum(np.max(v[:,1::6],axis=1),np.max(v[:,4::6],axis=1));minbal=np.min(v[:,3::6],axis=1);eligible=(minval>100)&(maxdd<55)&(minbal>100);rank=np.where(eligible,minbal,-1);inds=np.argsort(rank)[::-1];chosen=[];seen=set();profiles=[];md=json.load(open(R/'profit_priority_pool2/modules.json'))['modules']
    for j in inds:
        if rank[j]<0:break
        i=int(ids[j]);code=i//12;v=i%12;g=[1,3,5,6][v//3];buf=(v%3)*.025
        if code in seen:continue
        seen.add(code);guard,factor=p.GUARDS[g];bid=7840+len(chosen);args=(code,guard,factor,4);row=dict(base=bid,index=i,code=code,guard=float(guard),factor=float(factor),buffer=buf,train=r[i].tolist(),validation=[sim(a,*args,SPLIT,MID,sc,buf) for sc in range(4)],full=[sim(a,*args,START,MID,sc,buf) for sc in range(4)]);parts=[];mods=[]
        for m,rowmod in enumerate(md):
            risk=(code>>(2*m))&3
            if risk==0:continue
            sl,tp,hold=p.NV[rowmod['vector']];mods.append(dict(Id=m+1,Sl=sl,Tp=tp,Hold=hold,Risk=[0,0,2,3][risk]));parts.append(a[a[:,6]==m])
        arr=np.concatenate(parts);syms=sorted(set(arr[:,1].astype(int)));tapes={}
        for sym in syms:
            b=arr[arr[:,1]==sym];b=b[np.lexsort((b[:,6],b[:,0]))];t=np.zeros(len(b),dtype=DT);t['t']=b[:,0];t['symbol']=sym;t['side']=b[:,2];t['atr']=b[:,3];t['anchor']=b[:,4];t['trend']=1+((b[:,6].astype(np.int32)+1)<<8);f=R/'native_seed'/f'base{bid}_symbol{sym}.bin';t.tofile(f);tapes[str(sym)]={'rows':len(t),'sha256':hashlib.sha256(t.tobytes()).hexdigest()}
        seed=dict(Base=bid,Sl=2,Tp=5,Hold=4,Trend=0,Session=0,Risk=2,Universe=4 if len(syms)==2 else 1 if syms==[0] else 2,Day=2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12,Modules=mods,GuardStart=float(guard),GuardFactor=float(factor),EntrySizingBuffer=buf);profile=dict(Id=f'PROFIT_PATH_{bid}',Mode='off',Year=2012,EndYear=2018,Seed=seed,GrowthRisk=12,EarlyMask=5,EarlyThreshold=1000);row['profile']=profile;row['tapes']=tapes;chosen.append(row);profiles.append(profile)
        if len(chosen)>=2:break
    for path in 'AB':
        for co in (1,2):f=R/'native_runs'/f'profit_path_broad_{path.lower()}{co}';f.mkdir(exist_ok=True);(f/'profiles.json').write_text(json.dumps(profiles,indent=2))
    (O/'broad_finalists.json').write_text(json.dumps(dict(classification='RETROSPECTIVE_PATH_AWARE_PROXY_NOT_NATIVE',training_eligible=len(ids),validation_and_full_evaluated=len(ids),eligible=int(eligible.sum()),chosen=chosen,elapsed=time.monotonic()-st),indent=2));print('PATH_BROAD_DONE',int(eligible.sum()),[(x['base'],[v[0] for v in x['full']],[v[1] for v in x['full']]) for x in chosen],flush=True)
if __name__=='__main__':main()
