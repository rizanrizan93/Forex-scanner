"""Path-aware approximation of the seed order lifecycle, with 2s fill, post-fill budget closes,
A/B synthetic M1 path, and optional sizing reserve. Not C# parity. Research-only."""
import os
os.environ.setdefault('NUMBA_NUM_THREADS','2')
import json,time,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit,prange
import profit_priority_screen_20261130 as p
from regime_expansion import ROOT,DT,START,SPLIT,MID
from hetero_direction_screen_20261130 import read
R=ROOT;O=R/'profit_path_stress';O.mkdir(exist_ok=True)
# t is Unix minutes; native hash uses .NET ticks / 600000000 (minutes since 0001).
OFFSET=621355968000000000//600000000
@njit(cache=True)
def lowfirst(t,adverse):
    key=int(t)+OFFSET;key=key^(key>>17);return ((key^(0 if adverse else 1))&1)==0
@njit(cache=True)
def atsec(o,h,l,c,s,lf):
    f=l if lf else h;g=h if lf else l
    if s<=20:return o+(f-o)*s/20.
    if s<=40:return f+(g-f)*(s-20)/20.
    return g+(c-g)*(s-40)/19.
@njit(cache=True)
def path_out(meta,t,o,h,l,c,sp,vec,sym,cost,adverse):
    # t exit sec, pnl, min mark, max mark, planned per-risk, margin unit, entry cost,
    # actual per-risk, actual margin unit, immediate pnl, actual immediate mark, invalid-protection flag
    out=np.zeros((len(meta),12));sl,tp,hold=vec;slip=(.00001 if sym==0 else .05)*cost;fee=(.00003 if sym==0 else .03)*cost;minimum=.00005 if sym==0 else .5
    for k in range(len(meta)):
        z=meta[k];i=np.searchsorted(t,int(z[0]));sg=int(z[2]);atr=z[3];anchor=z[4];bid=o[i];spr=sp[i];entry0=bid+(spr if sg>0 else 0)+sg*slip;an=anchor+(spr if sg<0 else 0);dist=max(sl*atr,sg*(entry0-an),minimum);stop=entry0-sg*dist;target=entry0+sg*tp*dist;per=dist+2*fee+slip;ec=spr+slip+fee
        lf=lowfirst(t[i],adverse);bid2=atsec(o[i],h[i],l[i],c[i],2,lf);entry=bid2+(spr if sg>0 else 0)+sg*slip;quote=bid2+(spr if sg<0 else 0);instant=sg*(quote-entry)-slip-2*fee;mark=sg*(quote-entry)-fee;realrisk=max(0.,sg*(entry-stop))+2*fee+slip;invalid=sg*(target-quote)<=0 or sg*(quote-stop)<=0;deadline=min(t[i]+int(hold),t[i]//1440*1440+1200)
        mn=mark;mx=mark;endsec=t[i]*60+2;pnl=instant;done=False
        for j in range(i,len(t)):
            if t[j]>=MID:break
            lf=lowfirst(t[j],adverse);shift=sp[j] if sg<0 else 0.;s0=2 if j==i else 0
            if t[j]>=deadline:
                px=o[j]+shift;pnl=sg*(px-entry)-slip-2*fee;endsec=t[j]*60;done=True;break
            # Use vertices of each monotone segment. If protection crossed, binary search discrete second.
            prev=s0;prevpx=atsec(o[j],h[j],l[j],c[j],prev,lf)+shift
            for b in (20,40,59):
                if b<prev:continue
                nxt=atsec(o[j],h[j],l[j],c[j],b,lf)+shift
                first=prev
                crossed0=sg*(prevpx-stop)<=0 or sg*(prevpx-target)>=0
                crossed1=sg*(nxt-stop)<=0 or sg*(nxt-target)>=0
                if crossed0 or crossed1:
                    if not crossed0:
                        lo=prev+1;hi=b
                        while lo<hi:
                            md=(lo+hi)//2;px=atsec(o[j],h[j],l[j],c[j],md,lf)+shift
                            if sg*(px-stop)<=0 or sg*(px-target)>=0:hi=md
                            else:lo=md+1
                        first=lo
                    px=atsec(o[j],h[j],l[j],c[j],first,lf)+shift;v=sg*(px-entry)-fee;mn=min(mn,v);mx=max(mx,v);pnl=sg*(px-entry)-slip-2*fee;endsec=t[j]*60+first;done=True;break
                x=sg*(prevpx-entry)-fee;y=sg*(nxt-entry)-fee;mn=min(mn,x,y);mx=max(mx,x,y);prev=b;prevpx=nxt;pnl=sg*(nxt-entry)-slip-2*fee;endsec=t[j]*60+b
            if done:break
        out[k]=np.array([endsec,pnl,min(mn,pnl),max(mx,pnl),per,(bid+spr)/200.,ec,realrisk,(bid2+spr)/200.,instant,mark,(1.0 if invalid else 0.0)])
    return out
@njit(cache=True)
def sim(a,code,g,f,daylim,start,end,sc,buffer):
    bal=100.;peak=100.;dd=0.;busy=-1.;day=-1;count=0;n=0;closed=0;off=7+sc*12
    for i in range(len(a)):
        t=a[i,0];m=int(a[i,6]);rr=p.RISKS[(code>>(2*m))&3]
        if rr==0 or t<start or t>=end or t*60<busy:continue
        if a[i,off]>=end*60:continue
        d=int(t)//1440
        if d!=day:day=d;count=0
        if count>=daylim:continue
        if dd>=.60:break
        if g>0 and 1-bal/peak>=g:rr*=f
        sym=int(a[i,1]);step=1000. if sym==0 else 1.;cap=2e6 if sym==0 else 2000.
        q=np.floor((1-buffer)*min(cap,bal*rr/(a[i,off+4]+rr*a[i,off+6]),bal*.5/(a[i,off+5]+.5*a[i,off+6]))/step)*step
        if q<step:continue
        count+=1;n+=1
        immediate=q*a[i,off+10];post=(q*a[i,off+7]>bal*rr+1e-8 or q*a[i,off+8]>.5*(bal+immediate)+1e-8 or a[i,off+11]>0)
        if post:
            v=q*a[i,off+9];dd=max(dd,1-(bal+min(immediate,v))/peak);bal+=v;busy=t*60+2+(3600 if v<0 else 300);closed+=1
        else:
            v=q*a[i,off+1];peak=max(peak,bal+q*a[i,off+3]);dd=max(dd,1-(bal+q*a[i,off+2])/peak);bal+=v;busy=a[i,off]+(3600 if v<0 else 300)
        peak=max(peak,bal);dd=max(dd,1-bal/peak)
        if bal<=0:break
    return bal,dd*100,n,closed

@njit(parallel=True,cache=True)
def grid(a,lo,hi):
    out=np.empty((hi-lo,12),np.float64)
    for j in prange(hi-lo):
        i=lo+j;code=i//12;variant=i%12;g=variant//3;buf=(variant%3)*.025;guard=p.GUARDS[[1,3,5,6][g],0];factor=p.GUARDS[[1,3,5,6][g],1]
        for sc in range(4):
            x=sim(a,code,guard,factor,4,START,SPLIT,sc,buf);out[j,sc*3]=x[0];out[j,sc*3+1]=x[1];out[j,sc*3+2]=x[2]
    return out

def build():
    folder=R/'profit_priority_pool2';a=np.load(folder/'events.npy')[:,:7];mods=json.load(open(folder/'modules.json'))['modules'];arr=np.zeros((len(a),55));arr[:,:7]=a
    for sym in (0,1):
        d=read(sym);t=d.index.asi8//60000000000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001)
        for m,md in enumerate(mods):
            ix=np.flatnonzero((a[:,1]==sym)&(a[:,6]==m));v=a[ix];vec=np.array(p.VECS[md['vector']]);
            if not len(ix):continue
            assert np.array_equal(t[np.searchsorted(t,v[:,0].astype(np.int64))],v[:,0]);
            for sc,(ad,co) in enumerate(((True,1),(True,2),(False,1),(False,2))):arr[ix,7+sc*12:7+(sc+1)*12]=path_out(v,t,o,h,l,c,sp,vec,sym,co,ad)
        del d,t,o,h,l,c,sp
    np.save(O/'events.npy',arr);print('PATH_EVENTS',len(arr),flush=True)
    # Compare known candidate exact input with path-aware proxy; discrepancy remains measurable.
    controls=[]
    for x in json.load(open(folder/'broad_finalists.json'))['chosen']:
        for sc in range(4):controls.append(dict(base=x['base'],scenario=sc,result=sim(arr,x['code'],x['guard'],x['factor'],x['day'],START,MID,sc,0)))
    (O/'calibration.json').write_text(json.dumps(controls,indent=2));print('CALIBRATION',controls,flush=True)

def main():
    build();a=np.load(O/'events.npy');train=a[(a[:,0]>=START)&(a[:,0]<SPLIT)];size=4**8*12;batch=8192;r=np.lib.format.open_memmap(O/'grid.npy',mode='w+',shape=(size,12),dtype='float64');st=time.monotonic()
    for lo in range(0,size,batch):
        hi=min(lo+batch,size);r[lo:hi]=grid(train,lo,hi);r.flush();(O/'progress.json').write_text(json.dumps(dict(completed=hi,total=size,scenario_evaluations=hi*4)))
        if lo%65536==0 or hi==size:print('PATH_GRID',hi,size,round(time.monotonic()-st,1),flush=True)
    minimum=np.min(r[:,::3],axis=1);dd=np.max(r[:,1::3],axis=1);n=np.min(r[:,2::3],axis=1);rank=np.where((dd<55)&(n>=30),minimum,-1);ix=np.argsort(rank)[::-1];rows=[];seen=set()
    for i in ix:
        if rank[i]<=100:break
        code=int(i)//12;v=int(i)%12;g=[1,3,5,6][v//3];b=(v%3)*.025
        if code in seen:continue
        seen.add(code);args=(code,p.GUARDS[g,0],p.GUARDS[g,1],4);val=[sim(a,*args,SPLIT,MID,sc,b) for sc in range(4)];full=[sim(a,*args,START,MID,sc,b) for sc in range(4)];rows.append(dict(index=int(i),code=code,guard=float(args[1]),factor=float(args[2]),buffer=b,train=r[i].tolist(),validation=val,full=full,valid=all(x[0]>100 and x[1]<60 for x in val+full)))
        if len(rows)>=300:break
    valid=sorted([x for x in rows if x['valid']],key=lambda x:min(y[0] for y in x['full']),reverse=True);chosen=valid[:2];profiles=[];md=json.load(open(R/'profit_priority_pool2/modules.json'))['modules']
    for j,x in enumerate(chosen):
        base=7830+j;mods=[];parts=[]
        for m in range(8):
            risk=(x['code']>>(2*m))&3
            if not risk:continue
            sl,tp,hold=p.NV[md[m]['vector']];mods.append(dict(Id=m+1,Sl=sl,Tp=tp,Hold=hold,Risk=[0,0,2,3][risk]));parts.append(a[a[:,6]==m])
        arr=np.concatenate(parts);syms=sorted(set(arr[:,1].astype(int)));x['base']=base;x['tapes']={}
        for sym in syms:
            v=arr[arr[:,1]==sym];v=v[np.lexsort((v[:,6],v[:,0]))];t=np.zeros(len(v),dtype=DT);t['t']=v[:,0];t['symbol']=sym;t['side']=v[:,2];t['atr']=v[:,3];t['anchor']=v[:,4];t['trend']=1+((v[:,6].astype(np.int32)+1)<<8);f=R/'native_seed'/f'base{base}_symbol{sym}.bin';t.tofile(f);x['tapes'][str(sym)]={'rows':len(t),'sha256':hashlib.sha256(t.tobytes()).hexdigest()}
        seed=dict(Base=base,Sl=2,Tp=5,Hold=4,Trend=0,Session=0,Risk=2,Universe=4 if len(syms)==2 else 1 if syms==[0] else 2,Day=2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12,Modules=mods,GuardStart=x['guard'],GuardFactor=x['factor'],EntrySizingBuffer=x['buffer']);profile=dict(Id=f'PROFIT_PATH_{base}',Mode='off',Year=2012,EndYear=2018,Seed=seed,GrowthRisk=12,EarlyMask=5,EarlyThreshold=1000);x['profile']=profile;profiles.append(profile)
    for path in 'AB':
        for co in (1,2):f=R/'native_runs'/f'profit_path_{path.lower()}{co}';f.mkdir(exist_ok=True);(f/'profiles.json').write_text(json.dumps(profiles,indent=2))
    (O/'finalists.json').write_text(json.dumps(dict(classification='PATH_AWARE_PROXY_NOT_NATIVE',configurations=size,scenario_evaluations=size*4,training_eligible=int((rank>100).sum()),finalists=len(rows),valid=len(valid),chosen=chosen,rows=rows),indent=2));print('PATH_DONE',len(valid),[(x['base'],[v[0] for v in x['full']],[v[1] for v in x['full']]) for x in chosen],flush=True)
if __name__=='__main__':main()
