"""Causal per-module shadow expectancy filter, path-aware proxy. No future outcome available
until its modeled close. One virtual open basket per module, no calendar switch, no risk increase.
Training selection 2012-15; reused 2016-18 validation is not independent OOS."""
import os
os.environ['NUMBA_NUM_THREADS']='1';os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import numpy as np,json,time
from numba import njit
from profit_path_stress_20261130 import START,SPLIT,MID,p,R,O
D=R/'profit_adaptive';D.mkdir(exist_ok=True)
LOOKS=(8,16,32,64);THRESH=(-.10,0.,.05,.10);FLOORS=(0.,.25,.5,.75);WARM=(4,8);GUARDS=((.25,.5),(.3,.35),(.2,.5));BUFFERS=(.025,.05)
@njit(cache=True)
def score(a,look,sc):
    off=7+sc*12;ring=np.zeros((8,look));n=np.zeros(8,np.int64);nxt=np.zeros(8,np.int64);total=np.zeros(8);due=np.full(8,-1.);cool=np.full(8,-1.);r=np.zeros(8);result=np.zeros((len(a),2))
    for i in range(len(a)):
        t=a[i,0]*60;m=int(a[i,6])
        # All completed virtual trades are recorded strictly before the new signal.
        for j in range(8):
            if due[j]>=0 and due[j]<t:
                k=nxt[j];total[j]+=r[j]-ring[j,k];ring[j,k]=r[j];nxt[j]=(k+1)%look;n[j]=min(look,n[j]+1);due[j]=-1.
        result[i,0]=total[m]/n[m] if n[m] else 0.;result[i,1]=n[m]
        if due[m]>=0 or cool[m]>t:continue
        if a[i,off+4]<=0:continue
        bad=a[i,off+11]>0.;v=a[i,off+9] if bad else a[i,off+1];r[m]=v/a[i,off+4];due[m]=t+2 if bad else a[i,off];cool[m]=due[m]+(3600 if v<0 else 300)
    return result
@njit(cache=True)
def sim(a,scores,code,g,f,daylim,start,end,sc,buffer,threshold,floor,warm):
    bal=100.;peak=100.;dd=0.;busy=-1.;day=-1;count=0;n=0;closed=0;off=7+sc*12;reduced=0
    for i in range(len(a)):
        t=a[i,0];m=int(a[i,6]);rr=p.RISKS[(code>>(2*m))&3]
        if rr==0 or t<start or t>=end or t*60<busy:continue
        if a[i,off]>=end*60:continue
        d=int(t)//1440
        if d!=day:day=d;count=0
        if count>=daylim:continue
        if dd>=.60:break
        if scores[i,1]>=warm and scores[i,0]<threshold:
            rr*=floor;reduced+=1
        if rr<=0:continue
        if g>0 and 1-bal/peak>=g:rr*=f
        sym=int(a[i,1]);step=1000. if sym==0 else 1.;cap=2e6 if sym==0 else 2000.
        q=np.floor((1-buffer)*min(cap,bal*rr/(a[i,off+4]+rr*a[i,off+6]),bal*.5/(a[i,off+5]+.5*a[i,off+6]))/step)*step
        if q<step:continue
        count+=1;n+=1;immediate=q*a[i,off+10];post=(q*a[i,off+7]>bal*rr+1e-8 or q*a[i,off+8]>.5*(bal+immediate)+1e-8 or a[i,off+11]>0)
        if post:
            v=q*a[i,off+9];dd=max(dd,1-(bal+min(immediate,v))/peak);bal+=v;busy=t*60+2+(3600 if v<0 else 300);closed+=1
        else:
            v=q*a[i,off+1];peak=max(peak,bal+q*a[i,off+3]);dd=max(dd,1-(bal+q*a[i,off+2])/peak);bal+=v;busy=a[i,off]+(3600 if v<0 else 300)
        peak=max(peak,bal);dd=max(dd,1-bal/peak)
        if bal<=0:break
    return bal,dd*100,n,closed,reduced

def main():
    a=np.load(O/'events.npy');scores=np.array([[score(a,k,s) for s in range(4)] for k in LOOKS]);np.save(D/'scores.npy',scores)
    # Exact prefix audit: scores available before 2016 must not change if future signals are removed.
    ii=a[:,0]<SPLIT
    for k,L in enumerate(LOOKS):
        for s in range(4):assert np.array_equal(score(a[ii],L,s),scores[k,s,ii])
    # 64 diverse base risk codes, selected from TRAINING rankings, not by future outcomes.
    raw=np.load(O/'grid.npy',mmap_mode='r');minimum=np.min(raw[:,::3],axis=1);dd=np.max(raw[:,1::3],axis=1);n=np.min(raw[:,2::3],axis=1);ix=np.argsort(np.where((dd<55)&(n>=30),minimum,-1))[::-1];codes=[]
    for i in ix:
        c=int(i)//12
        if c not in codes:codes.append(c)
        if len(codes)==62:break
    for x in json.load(open(O/'broad_finalists.json'))['chosen']:
        if x['code'] not in codes:codes.append(x['code'])
    st=time.monotonic();params=[];rows=[];i=0;valid=[]
    for code in codes:
        for k,L in enumerate(LOOKS):
            for threshold in THRESH:
                for floor in FLOORS:
                    for warm in WARM:
                        if warm>L:continue
                        for g,f in GUARDS:
                            for buf in BUFFERS:
                                args=(int(code),float(g),float(f),4);train=[sim(a,scores[k,s],*args,START,SPLIT,s,buf,threshold,floor,warm) for s in range(4)];params.append([code,k,threshold,floor,warm,g,f,buf]);rows.append([z for x in train for z in x]);i+=1
        print('ADAPTIVE_TRAIN',i,len(codes),round(time.monotonic()-st,1),flush=True)
    rows=np.array(rows);params=np.array(params);np.save(D/'train.npy',rows);np.save(D/'params.npy',params)
    eligible=np.flatnonzero((rows[:,::5].min(1)>100)&(rows[:,1::5].max(1)<55)&(rows[:,2::5].min(1)>=30));out=np.zeros((len(eligible),40))
    for j,i in enumerate(eligible):
        code,k,threshold,floor,warm,g,f,buf=params[i];k=int(k);args=(int(code),g,f,4);val=[sim(a,scores[k,s],*args,SPLIT,MID,s,buf,threshold,floor,int(warm)) for s in range(4)];full=[sim(a,scores[k,s],*args,START,MID,s,buf,threshold,floor,int(warm)) for s in range(4)];out[j]=[z for x in val+full for z in x]
        if all(x[0]>100 and x[1]<55 for x in val+full):valid.append((min(x[0] for x in full),int(i),val,full))
    np.save(D/'validation.npy',out);np.save(D/'eligible.npy',eligible);valid.sort(reverse=True);chosen=[]
    for _,i,val,full in valid[:10]:chosen.append(dict(index=i,params=params[i].tolist(),train=rows[i].tolist(),validation=val,full=full))
    r=dict(classification='CAUSAL_SHADOW_EXPECTANCY_PROXY_NOT_NATIVE',configs=len(params),training_evaluations=4*len(params),eligible=len(eligible),validation_evaluations=8*len(eligible),passes=len(valid),prefix_audit=True,chosen=chosen,elapsed_seconds=time.monotonic()-st);(D/'results.json').write_text(json.dumps(r,indent=2));print('ADAPTIVE_DONE',json.dumps({k:v for k,v in r.items() if k!='chosen'}),flush=True)
if __name__=='__main__':main()
