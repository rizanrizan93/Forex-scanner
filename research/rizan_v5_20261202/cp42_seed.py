#!/usr/bin/env python3
"""CP42 prospective source. All shadow outcomes are quarantined until both
legs have settled and their availability is strictly before decision time.
This is signal generation, NOT native trading replay.
"""
from pathlib import Path
import argparse, collections, heapq, hashlib, json, struct, shutil
import numpy as np
import pandas as pd
from numba import njit

CONTRACTS=((0,1,1,.35,2,60),(1,2,2,.75,3,120),(1,3,3,.75,4,240))
RISKS=(.02,.03,.04,.05)
CUT=pd.Timestamp('2026-11-13T03:00:00Z')
START=pd.Timestamp('2012-01-01T00:00:00Z')
ROOT=Path('/mnt/data/cp41_work/cp41_runs')
DATA=Path('/mnt/data/cp41_work/RIZAN_NOVEMBER_REPLAY_AND_ENTRY_AUDIT_20261113/november_research/data/corrected')
FILES=['eur_2012_2026.csv','xau_2012_2026.csv']
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')])
assert DT.itemsize==40

def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

@njit(cache=True)
def simulate(t,o,h,l,sp,i,side,atr,anchor,sid,sl,tr,hold,cost):
    slip=(.00001 if sid==0 else .05)*cost
    fee=(.00003 if sid==0 else .03)*cost
    spread=sp[i]*cost
    entry=o[i]+(spread if side>0 else 0)+side*slip
    a=anchor+(spread if side<0 else 0)
    dist=max(sl*atr,side*(entry-a),.00005 if sid==0 else .5)
    stop=entry-side*dist; target=entry+side*tr*dist
    end=min(t[i]+hold,(t[i]//1440)*1440+1200)
    for j in range(i,len(t)):
        spr=sp[j]*cost;op=o[j]+(spr if side<0 else 0)
        bad=l[j] if side>0 else h[j]+spr
        good=h[j] if side>0 else l[j]+spr
        fill=0.;hit=True
        if side*(op-stop)<=0:fill=op-side*slip
        elif side*(op-target)>=0:fill=target-side*slip
        elif t[j]>=end:fill=op-side*slip
        elif side*(bad-stop)<=0:fill=stop-side*slip
        elif side*(good-target)>=0:fill=target-side*slip
        else:hit=False
        if hit:
            roll=entry*.00030*(t[j]//1440-t[i]//1440)*cost if sid==1 else 0.
            return t[j]+1,(side*(fill-entry)-2*fee-roll)/(dist+2*fee+slip),dist,spread+slip+fee,2*fee+slip
    return 9223372036854775807,0.,dist,spread+slip+fee,2*fee+slip

@njit(cache=True)
def evaluate(t,o,h,l,sp,ix,side,atr,anchor,sid):
    n=len(ix); av=np.empty((n,3),np.int64); rs=np.empty((n,3)); budget=np.empty((n,3,3))
    for i in range(n):
      for c in range(3):
        sl=.35 if c==0 else .75; tr=2.+c; hold=60*(2**c)
        a,x,_,_,_=simulate(t,o,h,l,sp,ix[i],side[i],atr[i],anchor[i],sid,sl,tr,hold,1)
        b,y,d,ec,fc=simulate(t,o,h,l,sp,ix[i],side[i],atr[i],anchor[i],sid,sl,tr,hold,2)
        av[i,c]=max(a,b);rs[i,c]=min(x,y);budget[i,c,0]=d+fc;budget[i,c,1]=ec;budget[i,c,2]=o[ix[i]]/200.
    return av,rs,budget

def get_rows(path,sid,cut):
    # CSV is original verified input. The physical prefix is a separate file.
    cols=['timestamp','open','high','low','close']+(['spread'] if sid else [])
    if path.suffix=='.pkl':df=pd.read_pickle(path)[cols]
    else:df=pd.read_csv(path,usecols=cols,parse_dates=['timestamp'],date_format='%Y-%m-%d %H:%M:%S%z')
    df=df[df.timestamp<cut];df=df.set_index('timestamp');assert df.index.is_monotonic_increasing and df.index.is_unique
    return df

def raw_signals(df):
    b=df.resample('15min',label='right',closed='left').agg({'open':'first','high':'max','low':'min','close':'last'});count=df.close.resample('15min',label='right',closed='left').count()
    b=b[count==15].copy(); o,h,l,c=[b[x] for x in ('open','high','low','close')];prev=c.shift(1)
    atr=pd.concat([h-l,(h-prev).abs(),(l-prev).abs()],axis=1).max(axis=1).rolling(14,min_periods=14).mean()
    fast=c.ewm(span=20,adjust=False,min_periods=80).mean();slow=c.ewm(span=80,adjust=False,min_periods=80).mean();up=fast>slow;down=fast<slow
    mean=c.rolling(20).mean();std=c.rolling(20).std(ddof=0);range_=abs(fast-slow)<=atr
    H=lambda n:h.shift(1).rolling(n).max();L=lambda n:l.shift(1).rolling(n).min()
    compressed=atr.shift(1)<atr.shift(1).rolling(96).median()*.8
    cond=[(20,1,(c>H(16))&up),(20,-1,(c<L(16))&down),
          (21,1,up&(l<=fast)&(c>fast)&(c>o)),(21,-1,down&(h>=fast)&(c<fast)&(c<o)),
          (22,1,(l<L(12))&(c>L(12))&(c>o)),(22,-1,(h>H(12))&(c<H(12))&(c<o)),
          (23,1,range_&(l<mean-1.5*std)&(c>mean-1.5*std)&(c>o)),(23,-1,range_&(h>mean+1.5*std)&(c<mean+1.5*std)&(c<o)),
          (24,1,compressed&(c>H(8))),(24,-1,compressed&(c<L(8)))]
    session=(b.index>=START)&(b.index.hour>=7)&(b.index.hour<17)&(b.index.dayofweek<5)&(atr>0)&fast.notna()
    records=[]
    for family,side,mask in cond:
        ix=b.index[mask & session];aa=atr.loc[ix].to_numpy();anc=(l.loc[ix].to_numpy()-.1*aa if side>0 else h.loc[ix].to_numpy()+.1*aa) if family==22 else c.loc[ix].to_numpy()-side*.35*aa
        z=df.index.get_indexer(ix);ok=z>=0
        z=z[ok];ix=ix[ok];aa=aa[ok];anc=anc[ok];ok=side*(df.open.to_numpy()[z]-anc)>0
        records.extend(zip(z[ok].tolist(),[family]*int(ok.sum()),[side]*int(ok.sum()),aa[ok].tolist(),anc[ok].tolist()))
    records.sort(key=lambda r:(r[0],r[1],r[2]));return np.array(records,dtype=float).reshape(-1,5)

def select(df,sid):
    raw=raw_signals(df);ix=raw[:,0].astype(np.int64);fam=raw[:,1].astype(np.int64);side=raw[:,2].astype(np.int64);atr=raw[:,3];anchor=raw[:,4]
    t=df.index.asi8//60_000_000_000;sp=df.spread.to_numpy() if sid else np.full(len(df),.00001)
    avail,r,budget=evaluate(t,df.open.to_numpy(),df.high.to_numpy(),df.low.to_numpy(),sp,ix,side,atr,anchor,sid)
    print('SHADOW',sid,len(raw),flush=True)
    hist=collections.defaultdict(lambda:collections.deque(maxlen=32));pending=[];out=[];afford_denials=0;ranked=0;chosen_family=collections.Counter();shadow_count=0
    i=0
    while i<len(raw):
        j=i+1
        while j<len(raw) and ix[j]==ix[i]:j+=1
        at=int(t[ix[i]])
        while pending and pending[0][0]<at:
            when,seq,f,k,x=heapq.heappop(pending);hist[f,k].append(x);shadow_count+=1
        best=None
        for z in range(i,j):
          f=int(fam[z])
          for k in range(3):
            h=hist[f,k];n=len(h);score=sum(h)/(n+16)
            if n>=16 and score>=.025:
              ranked+=1;ri=3 if score>=.4 else 2 if score>=.225 else 1 if score>=.075 else 0
              risk=RISKS[ri];unit=1000 if sid==0 else 1
              d,ec,margin=budget[z,k];feasible=(unit*(d+risk*ec)<=100*risk and unit*(margin+.4*ec)<=40 and unit*(d+.06*ec)<=6)
              if not feasible:afford_denials+=1
              else:
                key=(score,-f,-k,-int(side[z]));
                if best is None or key>best[0]:best=(key,z,k,ri,score,n)
            # Adding shadow event is safe only after ranking. Heap prevents use before availability.
            heapq.heappush(pending,(int(avail[z,k]),z,f,k,float(r[z,k])))
        if best:
            _,z,k,ri,score,n=best;f=int(fam[z]);chosen_family[f]+=1
            out.append(dict(t=at,symbol=sid,family=f,contract=k,risk=ri,side=int(side[z]),atr=float(atr[z]),anchor=float(anchor[z]),score=score,matured=n))
        i=j
    audit=dict(raw=len(raw),shadow_trade_cost_evals=len(raw)*3*2,matured_paired_shadows=shadow_count,ranked=ranked,afford_denials=afford_denials,chosen=len(out),family=dict(chosen_family))
    return out,audit

def tape(rows,sid):
    return b''.join(struct.pack('<qiiiidd',x['t'],0,sid,x['side'],(x['family']*100+x['contract']*10+x['risk'])*256+1,x['atr'],x['anchor']) for x in rows if x['symbol']==sid)

def make_profiles(root,rows,control):
    for arm in ['AFFORDABLE_NEW','AUGMENTED']:
        out=root/arm/'profile';seed=out/'seed';seed.mkdir(parents=True,exist_ok=True)
        cfg=json.loads((control/'profile/frozen_profile.json').read_text());cfg[0]['Seed']['Base']=40042 if arm=='AFFORDABLE_NEW' else 40043
        base=cfg[0]['Seed']['Base'];mods=cfg[0]['Seed']['Modules'] if arm=='AUGMENTED' else []
        mods += [dict(Id=f*100+k*10+r,Sl=sl,Tp=tp,Hold=hold,Risk=r) for f in range(20,25) for k,(sl,tp,hold,*_) in enumerate(CONTRACTS) for r in range(4)];cfg[0]['Seed']['Modules']=mods
        (out/'frozen_profile.json').write_text(json.dumps(cfg,indent=2)+'\n')
        shutil.copy2(control/'profile/seed/gate_D1_756.txt',seed/'gate_D1_756.txt')
        for sid in (0,1):
            b=tape(rows,sid)
            if arm=='AUGMENTED':
                old=np.fromfile(control/f'profile/seed/base40040_symbol{sid}.bin',dtype=DT);new=np.frombuffer(b,dtype=DT);new=new[~np.isin(new['t'],old['t'])];merged=np.concatenate([old,new]);merged.sort(order=['t']);b=merged.tobytes()
            p=seed/f'base{base}_symbol{sid}.bin';p.write_bytes(b);print('TAPE',arm,sid,len(b)//40,sha(p),flush=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path);ap.add_argument('--prefix',action='store_true');a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    control=ROOT/'prefix2019' if a.prefix else ROOT;cut=pd.Timestamp('2020-01-01T00:00:00Z') if a.prefix else CUT
    rows=[];aud={}
    for sid,name in enumerate(FILES):
        p=control/name if a.prefix else DATA/(name+'.pkl');df=get_rows(p,sid,cut);r,b=select(df,sid);rows.extend(r);aud[str(sid)]=b;print('SELECTION',sid,b,flush=True);del df
    rows.sort(key=lambda x:(x['t'],x['symbol']));(a.out/'choices.json').write_text(json.dumps(rows,separators=(',',':'))+'\n');(a.out/'selection_audit.json').write_text(json.dumps(aud,indent=2)+'\n');make_profiles(a.out,rows,control)
if __name__=='__main__':main()
