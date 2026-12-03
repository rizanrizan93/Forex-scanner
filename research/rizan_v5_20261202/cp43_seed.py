#!/usr/bin/env python3
"""CP43 distinct-day causal selector. Reuse exact CP42 price signal/contract source.
All historical shadow evidence strictly available before decision. No new native sizing rules.
"""
from pathlib import Path
import sys,argparse,collections,heapq,json,shutil,math
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'cp42_work'))
from cp42_seed import ROOT,DATA,FILES,CUT,DT,CONTRACTS,sha,get_rows,raw_signals,evaluate,tape

def select(df,sid):
    raw=raw_signals(df);ix=raw[:,0].astype(np.int64);fam=raw[:,1].astype(np.int64);side=raw[:,2].astype(np.int64);atr=raw[:,3];anchor=raw[:,4]
    t=df.index.asi8//60_000_000_000;sp=df.spread.to_numpy() if sid else np.full(len(df),.00001)
    avail,r,budget=evaluate(t,df.open.to_numpy(),df.high.to_numpy(),df.low.to_numpy(),sp,ix,side,atr,anchor,sid)
    hist=collections.defaultdict(lambda:collections.deque(maxlen=96));pending=[];lastday={};out=[];afford_denials=0;eligible=0;ranked=0;chosen_family=collections.Counter();shadow_count=0;unit=1000 if sid==0 else 1
    i=0
    while i<len(raw):
        j=i+1
        while j<len(raw) and ix[j]==ix[i]:j+=1
        at=int(t[ix[i]]);day=at//1440
        while pending and pending[0][0]<at:
            when,seq,f,k,x=heapq.heappop(pending);hist[f,k].append(x);shadow_count+=1
        best=None
        for z in range(i,j):
          f=int(fam[z])
          for k in range(3):
            d,ec,margin=budget[z,k];feasible=(unit*(d+.02*ec)<=2 and unit*(margin+.4*ec)<=40 and unit*(d+.06*ec)<=6)
            if not feasible:afford_denials+=1;continue
            if lastday.get((f,k))==day:continue
            lastday[f,k]=day;eligible+=1
            h=hist[f,k];n=len(h)
            if n>=32:
                v=np.asarray(h);score=float(v.mean()-v.std(ddof=1)/math.sqrt(n));recent=float(v[-32:].mean())
                if score>.025 and recent>.025:
                    ranked+=1;key=(score,-f,-k,-int(side[z]))
                    if best is None or key>best[0]:best=(key,z,k,score,n,recent)
            heapq.heappush(pending,(int(avail[z,k]),z,f,k,float(r[z,k])))
        if best:
            _,z,k,score,n,recent=best;f=int(fam[z]);chosen_family[f]+=1
            out.append(dict(t=at,symbol=sid,family=f,contract=k,risk=0,side=int(side[z]),atr=float(atr[z]),anchor=float(anchor[z]),score=score,matured=n,recent_mean=recent))
        i=j
    audit=dict(raw=len(raw),shadow_trade_cost_evals=len(raw)*3*2,eligible_distinct_day_trials=eligible,matured_distinct_day_trials=shadow_count,ranked=ranked,afford_denials=afford_denials,chosen=len(out),family=dict(chosen_family))
    return out,audit

def make_profiles(root,rows,control):
    for arm in ['ROBUST_NEW','ROBUST_BLEND']:
        out=root/arm/'profile';seed=out/'seed';seed.mkdir(parents=True,exist_ok=True)
        cfg=json.loads((control/'profile/frozen_profile.json').read_text());cfg[0]['Seed']['Base']=40044 if arm=='ROBUST_NEW' else 40045
        base=cfg[0]['Seed']['Base'];mods=cfg[0]['Seed']['Modules'] if arm=='ROBUST_BLEND' else []
        mods += [dict(Id=f*100+k*10,Sl=sl,Tp=tp,Hold=hold,Risk=0) for f in range(20,25) for k,(sl,tp,hold,*_) in enumerate(CONTRACTS)];cfg[0]['Seed']['Modules']=mods
        (out/'frozen_profile.json').write_text(json.dumps(cfg,indent=2)+'\n');shutil.copy2(control/'profile/seed/gate_D1_756.txt',seed/'gate_D1_756.txt')
        for sid in (0,1):
            b=tape(rows,sid)
            if arm=='ROBUST_BLEND':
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
