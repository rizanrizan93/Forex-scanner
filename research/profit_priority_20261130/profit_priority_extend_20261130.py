"""Second pool from previously screened 7700 module set; retrospective 2016-18 selection.
Full chronological M1 outcome replay of every training-eligible config, no independence claim."""
import json,time,hashlib,sys
import numpy as np,pandas as pd
from numba import njit,prange
import profit_priority_screen_20261130 as p
from regime_expansion import ROOT,DT,START,SPLIT,MID,aligned
from hetero_direction_screen_20261130 import read
R=ROOT
@njit(parallel=True,cache=True)
def validate(a,ids):
    r=np.empty((len(ids),12),np.float64)
    for j in prange(len(ids)):
        i=ids[j];code=i//16;g=(i%16)//2;day=2 if i%2==0 else 4
        for cost in (1,2):
            v=p.replay(a,code,p.GUARDS[g,0],p.GUARDS[g,1],day,SPLIT,MID,cost)
            f=p.replay(a,code,p.GUARDS[g,0],p.GUARDS[g,1],day,START,MID,cost)
            off=(cost-1)*6;r[j,off]=v[0];r[j,off+1]=v[1];r[j,off+2]=v[2];r[j,off+3]=f[0];r[j,off+4]=f[1];r[j,off+5]=f[2]
    return r

def build_second():
    p.OUT=R/'profit_priority_pool2';p.OUT.mkdir(exist_ok=True);out=p.OUT;st=time.monotonic();profile=json.load(open(R/'native_runs/bull_bear_hetero_refine_b1/profiles.json'))[1];mods=[m for m in profile['Seed']['Modules'] if m['Id']!=1];assert len(mods)==8
    names=json.load(open(R/'hetero_direction_screen_results.json'))['module_names'];parts=[];meta=[]
    for j,m in enumerate(mods):
        v=(m['Sl'],m['Tp'],m['Hold']);vi=p.NV.index(v);meta.append(dict(id=j+1,old_id=m['Id'],key=[names[str(m['Id'])]],vector=vi))
    for sym in (0,1):
        d=read(sym);t=d.index.asi8//60000000000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001);tape=np.fromfile(R/'native_seed'/f'base7700_symbol{sym}.bin',dtype=DT)
        for j,m in enumerate(mods):
            z=tape[(tape['trend']>>8)==m['Id']];z=z[z['t']<MID];ix=np.searchsorted(t,z['t']);assert np.array_equal(t[ix],z['t']);v=np.column_stack([ix,z['side'],z['atr'],z['anchor'],np.ones(len(z))]);a=aligned(v,t,o,h,l,c,sp,sym,p.VECS[meta[j]['vector']]);a[:,6]=j;parts.append(a);meta[j]['rows']=meta[j].get('rows',0)+len(a)
        del d,t,o,h,l,c,sp,tape
    a=np.concatenate(parts);a=a[np.lexsort((a[:,6],a[:,0]))];np.save(out/'events.npy',a);(out/'modules.json').write_text(json.dumps(dict(classification='PREVIOUSLY_SELECTED_MODULES_RETROSPECTIVE',modules=meta,events=len(a),elapsed_seconds=time.monotonic()-st),indent=2));print('POOL2',len(a),meta,flush=True)

def broad(folder,base):
    p.OUT=R/folder;out=p.OUT;a=np.load(out/'events.npy');n=json.load(open(out/'grid_progress.json'))['completed'];r=np.load(out/'grid.npy',mmap_mode='r')[:n];s=np.minimum(r[:,0],r[:,1]);ids=np.flatnonzero((s>100)&(np.maximum(r[:,2],r[:,3])<55)&(np.minimum(r[:,4],r[:,5])>=30));st=time.monotonic();meta=json.load(open(out/'modules.json'));z=np.lib.format.open_memmap(out/'validation.npy',mode='w+',dtype='float64',shape=(len(ids),12));np.save(out/'validation_ids.npy',ids)
    for lo in range(0,len(ids),8192):
        hi=min(lo+8192,len(ids));z[lo:hi]=validate(a,ids[lo:hi]);z.flush()
        if lo%65536==0 or hi==len(ids):print('VALIDATE',folder,hi,len(ids),round(time.monotonic()-st,1),flush=True)
    v=np.asarray(z);minval=np.minimum(v[:,0],v[:,6]);maxdd=np.maximum.reduce([v[:,1],v[:,7],v[:,4],v[:,10]]);minbal=np.minimum(v[:,3],v[:,9]);eligible=(minval>100)&(maxdd<55)&(minbal>100);rank=np.where(eligible,minbal,-1);inds=np.argsort(rank)[::-1];chosen=[];seen=set();profiles=[]
    for j in inds:
        if rank[j]<0:break
        i=int(ids[j]);code=i//16;g=(i%16)//2;day=2 if i%2==0 else 4
        if code in seen:continue
        seen.add(code);guard,factor=p.GUARDS[g];bid=base+len(chosen);row=dict(base=bid,index=i,code=code,guard=float(guard),factor=float(factor),day=day,train=r[i].tolist(),validation=p.evaluate(a,code,guard,factor,day,SPLIT,MID),phase=p.evaluate(a,code,guard,factor,day,START,MID));parts=[];mods=[]
        for m,md in enumerate(meta['modules']):
            risk=(code>>(2*m))&3
            if risk==0:continue
            sl,tp,hold=p.NV[md['vector']];mods.append(dict(Id=m+1,Sl=sl,Tp=tp,Hold=hold,Risk=[0,0,2,3][risk]));parts.append(a[a[:,6]==m])
        arr=np.concatenate(parts);syms=sorted(set(arr[:,1].astype(int)));tapes={}
        for sym in syms:
            b=arr[arr[:,1]==sym];b=b[np.lexsort((b[:,6],b[:,0]))];t=np.zeros(len(b),dtype=DT);t['t']=b[:,0];t['symbol']=sym;t['side']=b[:,2];t['atr']=b[:,3];t['anchor']=b[:,4];t['trend']=1+((b[:,6].astype(np.int32)+1)<<8);f=R/'native_seed'/f'base{bid}_symbol{sym}.bin';t.tofile(f);tapes[str(sym)]={'rows':len(t),'sha256':hashlib.sha256(t.tobytes()).hexdigest()}
        seed=dict(Base=bid,Sl=2,Tp=5,Hold=4,Trend=0,Session=0,Risk=2,Universe=4 if len(syms)==2 else 1 if syms==[0] else 2,Day=1 if day==2 else 2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12,Modules=mods,GuardStart=float(guard),GuardFactor=float(factor));profile=dict(Id=f'PROFIT_REFINED_{bid}',Mode='off',Year=2012,EndYear=2018,Seed=seed,GrowthRisk=12,EarlyMask=5,EarlyThreshold=1000);row['profile']=profile;row['tapes']=tapes;chosen.append(row);profiles.append(profile)
        if len(chosen)>=3:break
    for co in (1,2):
        f=R/'native_runs'/f'{folder}_b{co}';f.mkdir(exist_ok=True);(f/'profiles.json').write_text(json.dumps(profiles,indent=2))
    report=dict(classification='RETROSPECTIVE_M1_OUTCOME_SCREEN_NOT_NATIVE',training_evaluated=n,training_eligible=len(ids),validation_and_full_evaluated=len(ids),eligible=int(eligible.sum()),selection='2016-18 reused for retrospective ranking; no independent holdout',chosen=chosen,elapsed_seconds=time.monotonic()-st);(out/'broad_finalists.json').write_text(json.dumps(report,indent=2));print('BROAD_DONE',folder,len(ids),int(eligible.sum()),[(x['base'],[y['balance'] for y in x['phase']],[y['dd_proxy_pct'] for y in x['phase']]) for x in chosen],flush=True)
if __name__=='__main__':
    broad('profit_priority',7810)
    build_second();p.search();broad('profit_priority_pool2',7820)
