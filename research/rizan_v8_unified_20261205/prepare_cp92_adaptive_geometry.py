"""CP92 diagnostic: mature paired-cost shadow geometry and risk selection.
Historical SOURCE15 pool, not independent prospective certification.
"""
import argparse, collections, heapq, json
from pathlib import Path
import numpy as np
import pandas as pd
from prepare_v9_cp17b import definitions
from run_replay import CANONICAL, SIGNALS, V7, verify, digest

# Native SeedModule validation requires Risk <= 3.
RISK=np.array([.02,.03,.04,.05])
SL=[.35,.75,1.25]; TP=[1.5,2,3,4,5,8]; HOLD=[30,60,120,240,480]
SCOPE,_,_=definitions(); DT=SCOPE['DT']; shadow=SCOPE['shadow']; mods=SCOPE['mods']

def contracts(m):
    c=mods[m]; original=(c['Sl'],c['Tp'],c['Hold'])
    return list(dict.fromkeys([original,(2,4,3),(1,5,4),(1,4,3),(2,3,3),(1,3,2)]))

def encode(m,g,r):
    return 2000+100*m+10*g+r

def choose(q,d,sid):
    t=d.index.asi8//60_000_000_000
    o,h,l=[d[k].to_numpy() for k in ('open','high','low')]
    sp=d.spread.to_numpy() if sid else np.full(len(d),.00001)
    hist=collections.defaultdict(lambda:collections.deque(maxlen=32))
    pending=[]; z=q.copy(); selected=collections.Counter(); matured=0
    for i,x in enumerate(q):
        at=int(x['t']); m=int(x['trend'])>>8; configs=contracts(m)
        while pending and pending[0][0]<at:
            _,_,family,rets=heapq.heappop(pending)
            hist[family].append(rets); matured+=1
        g,r=0,mods[m]['Risk']
        if len(hist[m])>=16:
            v=np.array(hist[m]); w=1+v[:,:,:,None]*RISK
            with np.errstate(divide='ignore',invalid='ignore'):
                log=np.where(w>0,np.log(w),-np.inf)
            scores=log.mean(axis=0).min(axis=1)
            if np.isfinite(scores).any():
                g,r=map(int,np.unravel_index(np.argmax(scores),scores.shape))
        z['trend'][i]=(encode(m,g,r)<<8)|(int(x['trend'])&255)
        selected[f'{m}:{g}:{r}']+=1
        j=np.searchsorted(t,at); assert j<len(t) and t[j]==at
        returns=[]; maturity=0
        for sl,tp,hold in configs:
            result=[]
            for cost in (1,2):
                end,ret=shadow(t,o,h,l,sp,j,int(x['side']),float(x['atr']),float(x['anchor']),sid,SL[sl],TP[tp],HOLD[hold],cost)
                maturity=max(maturity,int(end)); result.append(float(ret))
            returns.append(result)
        heapq.heappush(pending,(maturity,i,m,returns))
    return z,{'rows':len(z),'matured':matured,'selected':dict(selected)}

def prepare(inputs,source,output):
    output.mkdir()
    verify(inputs,CANONICAL); verify(source,SIGNALS)
    audit={}
    for sid,name in enumerate(('eur','xau')):
        cols=['timestamp','open','high','low']+(['spread'] if sid else [])
        size=5534545 if sid==0 else 5271503
        times=np.empty(size,dtype=np.int64)
        values={k:np.empty(size,dtype=np.float64) for k in cols if k!='timestamp'}
        n=0
        for frame in pd.read_csv(inputs/f'{name}_2012_2026.csv',usecols=cols,chunksize=100000,parse_dates=['timestamp'],date_format='ISO8601'):
            end=n+len(frame); times[n:end]=frame['timestamp'].array.asi8
            for k,a in values.items(): a[n:end]=frame[k].to_numpy()
            n=end
        assert n==size
        d=pd.DataFrame(values,index=pd.to_datetime(times,unit='ns',utc=True),copy=False)
        assert d.index.is_monotonic_increasing and d.index.is_unique
        filename=f'source15_symbol{sid}.bin'; q=np.fromfile(source/filename,DT); z,info=choose(q,d,sid)
        cut=pd.Timestamp('2016-01-01T00:00:00Z')
        pre=q['t']<cut.value//60_000_000_000
        prefix,_=choose(q[pre],d[d.index<cut],sid)
        assert prefix.tobytes()==z[pre].tobytes()
        assert all(np.array_equal(q[k],z[k]) for k in DT.names if k!='trend')
        assert np.array_equal(q['trend']&255,z['trend']&255)
        z.tofile(output/filename)
        audit[filename]={**info,'prefix_rows':len(prefix),'sha256':digest(output/filename)}
        print(name,audit[filename]['rows'],audit[filename]['matured'],flush=True)
    cfg=json.loads((V7/'cp17/source15/profile.json').read_text())
    cfg[0]['Seed']['Modules']=[dict(Id=encode(m,g,r),Sl=sl,Tp=tp,Hold=h,Risk=r) for m in mods for g,(sl,tp,h) in enumerate(contracts(m)) for r in range(len(RISK))]
    cfg[0]['Id']='CP92_CAUSAL_GEOMETRY'
    (output/'profile.json').write_text(json.dumps(cfg,indent=2)+'\n')
    (output/'manifest.json').write_text(json.dumps({'classification':'CAUSAL_MATURED_SHADOW_GEOMETRY_DIAGNOSTIC_HISTORICAL_FAMILY_POOL','source15':SIGNALS,'canonical':CANONICAL,'physical_prefix_exact':True,'contracts':{m:contracts(m) for m in mods},'risks':RISK.tolist(),'audit':audit,'profile_sha256':digest(output/'profile.json')},indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for x in ('inputs','source15','output'):
        p.add_argument('--'+x,type=Path,required=True)
    a=p.parse_args(); prepare(a.inputs,a.source15,a.output)
