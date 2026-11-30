"""Research-only two-stage search. All grid configurations execute chronological M1 outcome replay;
no native parity implied. Two modeled costs, fixed sample, reused validation. No LIVE access."""
import os
os.environ.setdefault('NUMBA_NUM_THREADS','3')
from pathlib import Path
import time,json,hashlib,itertools
import numpy as np,pandas as pd
from numba import njit,prange
from regime_expansion import ROOT,DT,START,SPLIT,MID,aligned
from bull_bear_expansion_20261130 import generate
from hetero_direction_screen_20261130 import low_tf,read
from r1_seed_research import pack
R=ROOT;OUT=R/'profit_priority';OUT.mkdir(exist_ok=True)
VECS=[(1.25,8.,480),(.75,4.,240),(1.25,5.,240),(.75,3.,120)]
NV=[(2,5,4),(1,3,3),(2,4,3),(1,2,2)]
RISKS=np.array([0.,.02,.035,.05])
# Native module risk indices 0=.02,1=.03,2=.04,3=.05, so .035 is replaced by .04.
RISKS[2]=.04
GUARDS=np.array([[0.,1.],[.15,.35],[.20,.35],[.25,.35],[.25,.5],[.30,.35],[.30,.5],[.35,.65]])
@njit(cache=True)
def replay(a,code,guard,factor,daylim,start,end,co):
    bal=100.;peak=100.;dd=0.;busy=-1.;day=-1;count=0;n=0;wins=0;gp=0.;gl=0.;minbal=100.;unaff=0;day125=-1.;off=7+(co-1)*10
    for i in range(len(a)):
        t=a[i,0]
        if t<start or t>=end or t<=busy:continue
        m=int(a[i,6]);r=(code>>(2*m))&3;rr=RISKS[r]
        if rr==0:continue
        x=a[i,off+1]
        if x>=end:continue
        d=int(t)//1440
        if d!=day:day=d;count=0
        if count>=daylim:continue
        if dd>=.60:break
        if guard>0 and 1-bal/peak>=guard:rr*=factor
        s=int(a[i,1]);per=a[i,off+7];entry=a[i,off+8];ec=a[i,off+9];step=1000. if s==0 else 1.;cap=2e6 if s==0 else 2000.
        q=np.floor(min(bal*rr/(per+rr*ec),bal*.5/(entry/200+.5*ec),cap)/step)*step
        if q<step:unaff+=1;continue
        peak=max(peak,bal+q*a[i,off+6]);dd=max(dd,1-(bal+q*a[i,off+5])/peak);v=q*a[i,off+4];bal+=v;peak=max(peak,bal);dd=max(dd,1-bal/peak);busy=x+(60 if v<0 else 5);count+=1;n+=1;wins+=v>0;gp+=max(v,0);gl+=max(-v,0);minbal=min(minbal,bal)
        if day125<0 and bal>=125:day125=(x-start)/1440
        if bal<=0:break
    return bal,dd*100,n,wins,gp,gl,unaff,day125,minbal
@njit(parallel=True,cache=True)
def grid(a,lo,hi):
    result=np.empty((hi-lo,6),np.float64)
    for j in prange(hi-lo):
        i=lo+j;code=i//16;g=(i%16)//2;day=2 if i%2==0 else 4
        x=replay(a,code,GUARDS[g,0],GUARDS[g,1],day,START,SPLIT,1);y=replay(a,code,GUARDS[g,0],GUARDS[g,1],day,START,SPLIT,2)
        result[j,0]=x[0];result[j,1]=y[0];result[j,2]=x[1];result[j,3]=y[1];result[j,4]=x[2];result[j,5]=y[2]
    return result

def evaluate(a,code,guard,factor,day,b,e):return [pack(replay(a,code,guard,factor,day,b,e,c)) for c in (1,2)]
def score(z):
    return min(x['balance'] for x in z) if max(x['dd_proxy_pct'] for x in z)<55 and min(x['baskets'] for x in z)>=20 else -1

def build():
    stats=[];picks=[];st=time.monotonic();prefix=[];families=0
    for sym in (0,1):
        d=read(sym);t=d.index.asi8//60000000000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001)
        raw={('main',*k):v for k,v in generate(d,MID).items()};raw.update({('fast',*k):v for k,v in low_tf(d,MID).items()});cut=d[d.index<pd.Timestamp(SPLIT,unit='m',tz='UTC')];pr={('main',*k):v for k,v in generate(cut,SPLIT).items()};pr.update({('fast',*k):v for k,v in low_tf(cut,SPLIT).items()});idx=np.searchsorted(t,SPLIT)
        for k,v in raw.items():assert np.array_equal(v[v[:,0]<idx],pr[k]),(sym,k)
        prefix.append({'symbol':sym,'families':len(raw),'signals':sum(map(len,pr.values()))});del pr,cut
        # add previously validated directional incumbent as independent module
        if sym==1:
            p=np.fromfile(R/'native_seed/base7201_symbol1.bin',dtype=DT)
            for side in (1,-1):
                v=p[p['side']==side];ix=np.searchsorted(t,v['t']);assert np.array_equal(t[ix],v['t']);raw[('incumbent',60,side)]=np.column_stack([ix,v['side'],v['atr'],v['anchor'],np.ones(len(v))])
        families+=len(raw);best={1:[],-1:[]};seen=set()
        for k,v in raw.items():
            if len(v)<50:continue
            sig=hashlib.sha256(v.tobytes()).hexdigest()
            if sig in seen:continue
            seen.add(sig);side=int(v[0,1]);
            for vi,vec in enumerate(VECS):
                a=aligned(v,t,o,h,l,c,sp,sym,vec)
                if len(a)<40:continue
                z=evaluate(a,3,.25,.5,4,START,SPLIT);s=score(z)
                row={'sym':sym,'key':list(k),'vector':vi,'rows':len(a),'train':z,'score':s,'signal_sha':sig};stats.append(row)
                if s<0:continue
                # constrain search to training-period performance, no validation ranking here
                # Penalize poor performance on either training half; both dates precede holdout.
                cut2=(START+SPLIT)//2;f=[evaluate(a,3,.25,.5,4,b,e) for b,e in ((START,cut2),(cut2,SPLIT))];floor=min(x['balance'] for zz in f for x in zz);row['train_half_min']=floor;row['rank']=s*min(1.,floor/100.)**2
                best[side].append((row,a))
                best[side].sort(key=lambda u:u[0]['rank'],reverse=True);best[side]=best[side][:40]
        for side in (1,-1):
            got=[];ids=set();types=set()
            for row,a in best[side]:
                typ=tuple(row['key'][:3])+tuple(row['key'][-2:])
                if row['signal_sha'] in ids or typ in types:continue
                got.append((row,a));ids.add(row['signal_sha']);types.add(typ)
                if len(got)==2:break
            if len(got)<2:raise RuntimeError(('not enough modules',sym,side))
            picks.extend(got)
        del raw,d,t,o,h,l,c,sp,best
        print('MODULES',sym,'screened',len(stats),'chosen',[(x[0]['key'],x[0]['rank']) for x in picks],round(time.monotonic()-st,1),flush=True)
    a=[];mods=[]
    for m,(row,v) in enumerate(picks):
        v=v.copy();v[:,6]=m;a.append(v);mods.append(dict(row,id=m+1));
    a=np.concatenate(a);a=a[np.lexsort((a[:,6],a[:,0]))];np.save(OUT/'events.npy',a)
    meta={'classification':'M1_OUTCOME_SCREEN_NOT_NATIVE','families_generated':families,'unique_module_vector_evaluations':len(stats),'prefix':prefix,'modules':mods,'all_module_screen':stats,'events':len(a),'training_period':'2012-2015','validation_period':'2016-2018 reused','elapsed_seconds':time.monotonic()-st};(OUT/'modules.json').write_text(json.dumps(meta,indent=2));print('MODULE_STAGE_DONE',len(a),len(stats),flush=True)

def search():
    a=np.load(OUT/'events.npy');train=a[(a[:,0]>=START)&(a[:,0]<SPLIT)];meta=json.loads((OUT/'modules.json').read_text());size=4**8*16;batch=8192;progress=OUT/'grid_progress.json';st=time.monotonic();start=0
    if progress.exists():start=json.loads(progress.read_text())['completed'];r=np.lib.format.open_memmap(OUT/'grid.npy',mode='r+')
    else:r=np.lib.format.open_memmap(OUT/'grid.npy',mode='w+',dtype=np.float64,shape=(size,6))
    for lo in range(start,size,batch):
        hi=min(size,lo+batch);r[lo:hi]=grid(train,lo,hi);r.flush();tmp=progress.with_suffix('.tmp');tmp.write_text(json.dumps({'completed':hi,'total':size,'cost_evaluations':2*hi,'elapsed_current_process':time.monotonic()-st,'all_off_profiles':min(16,hi),'classification':'M1_OUTCOME_REPLAY_SCREEN_NOT_NATIVE'}));tmp.replace(progress)
        if lo%(batch*4)==0 or hi==size:print('GRID',hi,size,'seconds',round(time.monotonic()-st,1),flush=True)
    print('GRID_DONE',flush=True)

def finalists():
    a=np.load(OUT/'events.npy');meta=json.loads((OUT/'modules.json').read_text());p=json.loads((OUT/'grid_progress.json').read_text());n=p['completed'];r=np.load(OUT/'grid.npy',mmap_mode='r')[:n];s=np.minimum(r[:,0],r[:,1]);s[(np.maximum(r[:,2],r[:,3])>=55)|(np.minimum(r[:,4],r[:,5])<30)]=-1;ix=np.argsort(s)[::-1];rows=[];seen=set()
    # Select by training rank and diverse module-risk codes (one guard per code)
    for i in ix:
        if s[i]<=100:break
        code=int(i)//16;g=(int(i)%16)//2;day=2 if i%2==0 else 4
        if code in seen:continue
        seen.add(code);guard,factor=GUARDS[g];val=evaluate(a,code,guard,factor,day,SPLIT,MID);full=evaluate(a,code,guard,factor,day,START,MID);rows.append(dict(index=int(i),code=code,guard=float(guard),factor=float(factor),day=day,train=r[i].tolist(),validation=val,phase=full,valid=all(x['balance']>100 and x['dd_proxy_pct']<60 for x in val+full)))
        if len(rows)>=150:break
    robust=sorted([x for x in rows if x['valid']],key=lambda x:min(y['balance'] for y in x['phase']),reverse=True);chosen=robust[:3];profiles=[]
    for j,x in enumerate(chosen):
        bid=7800+j;code=x['code'];parts=[];mods=[]
        for m,row in enumerate(meta['modules']):
            risk=(code>>(2*m))&3
            if not risk:continue
            sl,tp,hold=NV[row['vector']];mods.append({'Id':m+1,'Sl':sl,'Tp':tp,'Hold':hold,'Risk':[0,0,2,3][risk]});v=a[a[:,6]==m];parts.append(v)
        arr=np.concatenate(parts);syms=sorted(set(arr[:,1].astype(int)));tapes={}
        for sym in syms:
            v=arr[arr[:,1]==sym];v=v[np.lexsort((v[:,6],v[:,0]))];p=np.zeros(len(v),dtype=DT);p['t']=v[:,0];p['symbol']=sym;p['side']=v[:,2];p['atr']=v[:,3];p['anchor']=v[:,4];p['trend']=1+((v[:,6].astype(np.int32)+1)<<8);f=R/'native_seed'/f'base{bid}_symbol{sym}.bin';p.tofile(f);tapes[str(sym)]={'rows':len(p),'sha256':hashlib.sha256(p.tobytes()).hexdigest()}
        profile=dict(Id=f'PROFIT_PHASE_A_{bid}',Mode='off',Year=2012,EndYear=2018,Seed=dict(Base=bid,Sl=2,Tp=5,Hold=4,Trend=0,Session=0,Risk=2,Universe=4 if len(syms)==2 else 1 if syms==[0] else 2,Day=1 if x['day']==2 else 2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e12,Modules=mods,GuardStart=x['guard'],GuardFactor=x['factor']),GrowthRisk=12,EarlyMask=5,EarlyThreshold=1000);x['base']=bid;x['tapes']=tapes;x['profile']=profile;profiles.append(profile)
    for cost in (1,2):
        f=R/'native_runs'/f'profit_phase_a_b{cost}';f.mkdir(exist_ok=True);(f/'profiles.json').write_text(json.dumps(profiles,indent=2))
    report=dict(classification='M1_OUTCOME_REPLAY_SCREEN_NOT_NATIVE',completed=n,valid_training=int(np.sum(s>100)),finalists=len(rows),valid_finalists=len(robust),chosen=chosen,rows=rows);(OUT/'finalists.json').write_text(json.dumps(report,indent=2));print('FINALISTS',n,len(robust),[(x['base'],[y['balance'] for y in x['phase']],[y['dd_proxy_pct'] for y in x['phase']]) for x in chosen],flush=True)
if __name__=='__main__':
    import sys
    mode=sys.argv[1] if len(sys.argv)>1 else 'all'
    if mode in ('all','build'):build()
    if mode in ('all','grid'):search()
    if mode in ('all','finalists'):finalists()
