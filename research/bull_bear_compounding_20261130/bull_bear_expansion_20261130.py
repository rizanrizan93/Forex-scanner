"""Causal side-specific incremental seed screen. Reused 2016-18 validation, not independent OOS.
C# uses one common execution vector (SL=1.25 ATR/anchor, TP=8R, hold=480m).
No native result inferred from proxy. No LIVE changes."""
import itertools,json,time,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from regime_expansion import ROOT,DT,T,START,SPLIT,MID,aligned,evaluate
from r1_seed_research import agg
from regime_router_screen_20261130 import regime
VEC=(1.25,8.,480)

def generate(d,cut):
 t=d.index.asi8//60_000_000_000;out={};h4=agg(d,240);h4['strength']=(h4.close.ewm(span=20,adjust=False).mean()-h4.close.ewm(span=80,adjust=False).mean())/h4.atr;h4['vol']=h4.atr/h4.atr.shift().rolling(60,min_periods=40).median();h4.index+=pd.Timedelta(hours=4)
 for tf in [15,30,60,120]:
  b=agg(d,tf);a=b.atr;at=b.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);j=h4.index.get_indexer(at,method='pad');k=np.maximum(j,0);age=(at.asi8-h4.index.asi8[k])/60e9;st=h4.strength.to_numpy()[k];vol=h4.vol.to_numpy()[k];common=(b['count'].to_numpy()==tf)&(tm>=START)&(tm<cut)&(at.dayofweek<5)&(at.hour>=6)&(at.hour<18)&(ix<len(t))&(t[safe]==tm)&(j>=80)&(age>=0)&(age<=480)&(h4['count'].to_numpy()[k]==240)&np.isfinite(st)&np.isfinite(vol)&(np.arange(len(b))>=160)&(a.to_numpy()>0);body=b.close-b.open;cp=(b.close-b.low)/(b.high-b.low).replace(0,np.nan);av=a.shift().rolling(60,min_periods=50).median();ema=b.close.ewm(span=20,adjust=False).mean();slow=b.close.ewm(span=80,adjust=False).mean()
  for side in [1,-1]:
   for lb,comp,bodylim in itertools.product([8,16,32],[.65,.85],[.35,.65]):
    top=b.high.shift().rolling(lb).max();bot=b.low.shift().rolling(lb).min();boundary=top if side==1 else bot;breakout=(side*(b.close-boundary)>.05*a)&(side*body>bodylim*a)&(a.shift()<comp*av);prior=boundary.where(breakout).shift().ffill(limit=3);retest=((b.low<=prior+.15*a) if side==1 else (b.high>=prior-.15*a))&(side*(b.close-prior)>.05*a)&(side*body>0)&((cp>.6) if side==1 else (cp<.4));
    for fam,test in [('break',breakout),('retest',retest)]:
     for mode in ['trend','range']:
      gate=(side*st>.7)&(vol<1.7) if mode=='trend' else (abs(st)<.7)&(vol<1.4)
      q=np.flatnonzero(common&gate&test.to_numpy());anchor=(b.low-.03*a if side==1 else b.high+.03*a).to_numpy()[q];out[(tf,side,lb,comp,bodylim,fam,mode)]=np.column_stack([ix[q],np.full(len(q),side),a.to_numpy()[q],anchor,np.ones(len(q))])
   for lb in [8,16,32]:
    top=b.high.shift().rolling(lb).max();bot=b.low.shift().rolling(lb).min();sweep=((b.low<bot)&(b.close>bot)&(cp>.7) if side==1 else (b.high>top)&(b.close<top)&(cp<.3))&(side*body>0);pullback=((b.low<ema)&(b.close>ema)&(ema>slow) if side==1 else (b.high>ema)&(b.close<ema)&(ema<slow))&(side*body>.35*a)
    for fam,test in [('sweep',sweep),('pullback',pullback)]:
     for mode in ['trend','range']:
      gate=(side*st>.7)&(vol<1.7) if mode=='trend' else (abs(st)<.7)&(vol<1.4);q=np.flatnonzero(common&gate&test.to_numpy());anchor=(b.low-.03*a if side==1 else b.high+.03*a).to_numpy()[q];out[(tf,side,lb,0,0,fam,mode)]=np.column_stack([ix[q],np.full(len(q),side),a.to_numpy()[q],anchor,np.ones(len(q))])
 return out

def merge(*parts):
 a=np.concatenate(parts);a=a[np.argsort(a[:,0],kind='stable')];return a[np.r_[True,a[1:,0]!=a[:-1,0]]] if len(a) else a

def metrics(a,risk=.05,day=2):
 return evaluate(a,risk,day,START,SPLIT)

def rank(z,nbase):
 v=min(x['balance'] for x in z);dd=max(x['dd_proxy_pct'] for x in z);n=min(x['baskets'] for x in z);return v*(n/max(1,nbase))**.65 if v>100 and dd<55 else -1.

def main():
 start=time.monotonic();raws={};tapes={};checks=[];base=None;side_rows=[]
 for sym,name in [(1,'xau'),(0,'eur')]:
  d=pd.read_csv(ROOT/'native_phase_a_inputs'/f'{name}_2012_2026.csv',usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []));d.index=pd.to_datetime(d.pop('timestamp'),utc=True,format='mixed');t=d.index.asi8//60_000_000_000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001)
  if sym==1:
   p=np.fromfile(ROOT/'native_seed/base7201_symbol1.bin',dtype=DT);p=p[p['t']<MID];i=np.searchsorted(t,p['t']);assert np.array_equal(t[i],p['t']);base=aligned(np.column_stack([i,p['side'],p['atr'],p['anchor'],p['trend']]),t,o,h,l,c,sp,sym,VEC);base=merge(base);base_train=metrics(base);nb=min(x['baskets'] for x in base_train)
  raw=generate(d,MID);pre=generate(d[d.index<pd.Timestamp(SPLIT,unit='m',tz='UTC')],SPLIT);si=np.searchsorted(t,SPLIT)
  for k,v in raw.items():assert np.array_equal(v[v[:,0]<si],pre[k]),(sym,k)
  checks.append({'symbol':name,'families':len(raw),'prefix_signals':sum(map(len,pre.values()))});del pre
  for key,a in raw.items():
   if len(a)<30:continue
   v=aligned(a,t,o,h,l,c,sp,sym,VEC);v=merge(v)
   if len(v)<30:continue
   train=metrics(merge(base,v));solo=metrics(v);score=rank(train,nb);sid=(sym,*key);tapes[sid]=v;side_rows.append({'key':sid,'train':train,'solo_train':solo,'score':score})
  print('SIDE_SCREEN',name,len(raw),len(side_rows),round(time.monotonic()-start,1),flush=True);del d,raw,o,h,l,c,sp,t
 # choose nonidentical top modules per direction, across assets. No validation used in training ranking.
 pools={}
 for side in [1,-1]:
  rr=sorted([r for r in side_rows if r['key'][2]==side and r['score']>0],key=lambda r:r['score'],reverse=True);seen=set();sel=[]
  for r in rr:
   k=tuple(r['key']);v=tapes[k];ident=hashlib.sha256(v[:,:6].tobytes()).hexdigest()
   if ident in seen:continue
   seen.add(ident);sel.append(k)
   if len(sel)==12:break
  pools[side]=[None]+sel
 rows=[];comb={}
 for buy,sell,risk,day in itertools.product(pools[1],pools[-1],[.03,.04,.05],[2,4]):
  parts=[base]+[tapes[k] for k in [buy,sell] if k is not None];a=merge(*parts);k=(buy,sell);comb[k]=a;z=metrics(a,risk,day);rows.append(dict(buy=buy,sell=sell,risk=risk,day=day,train=z,score=rank(z,nb)))
 rows.sort(key=lambda z:z['score'],reverse=True);sel=[];seen=set()
 for r in rows:
  k=(r['buy'],r['sell']);ident=(k,r['risk'],r['day'])
  if r['score']<0 or ident in seen:continue
  seen.add(ident);a=comb[k];r['validation']=evaluate(a,r['risk'],r['day'],SPLIT,MID);r['phase_a']=evaluate(a,r['risk'],r['day'],START,MID);sel.append(r)
  if len(sel)>=40:break
 valid=[r for r in sel if all(x['balance']>100 and x['dd_proxy_pct']<60 for x in r['validation']+r['phase_a'])];valid.sort(key=lambda r:rank(r['phase_a'],276),reverse=True)
 baseprofile=json.loads((ROOT/'native_runs/wide_new/neighbor_b1/profiles.json').read_text())[1];profiles=[]
 for side,di in [(1,1),(-1,2)]:
  profiles.append(dict(baseprofile,Id=f'BASE7201_{"BUY" if side==1 else "SELL"}',Seed=dict(baseprofile['Seed'],Direction=di)))
 # Preselect top 3 training-ranked robust finalists, plus high-frequency candidate.
 chosen=[];used=set()
 for r in valid+sel:
  k=(r['buy'],r['sell']);
  if k in used:continue
  used.add(k);chosen.append(r)
  if len(chosen)==4:break
 for i,r in enumerate(chosen):
  bid=7500+i;k=(r['buy'],r['sell']);a=comb[k];syms=sorted(set(a[:,1].astype(int)));r['base']=bid;r['tapes']={}
  for sym in syms:
   v=a[a[:,1]==sym];p=np.zeros(len(v),dtype=DT);p['t']=v[:,0];p['symbol']=sym;p['side']=v[:,2];p['atr']=v[:,3];p['anchor']=v[:,4];p['trend']=1;path=ROOT/'native_seed'/f'base{bid}_symbol{sym}.bin';p.tofile(path);r['tapes'][str(sym)]={'rows':len(p),'sha256':hashlib.sha256(p.tobytes()).hexdigest()}
  profiles.append(dict(baseprofile,Id=f'BULL_BEAR_{bid}',Seed=dict(baseprofile['Seed'],Base=bid,Universe=4 if len(syms)==2 else 2 if syms==[1] else 1,Risk=[.02,.03,.04,.05].index(r['risk']),Day=1 if r['day']==2 else 2,Direction=0)))
 for cost in [1,2]:
  p=ROOT/'native_runs'/f'bull_bear_b{cost}';p.mkdir(exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2))
 report={'classification':'M1_PROXY_SCREEN_NOT_NATIVE','method':'closed H4 trend/range gates, 7201 incumbent plus separate side additions, both costs, train 2012-15, reused validation 2016-18, one basket, no future regime; same common 8R vector, proxy costs and DD. Selection uses reused validation for native finalists, not OOS.','side_configs':len(side_rows),'combination_configs':len(rows),'prefix':checks,'base_train':base_train,'base_side_phase_a':{str(s):evaluate(base[base[:,2]==s],.05,2,START,MID) for s in [1,-1]},'valid_count':len(valid),'chosen':chosen,'finalists':sel,'all_side':side_rows,'all_combos':rows,'elapsed':time.monotonic()-start};(ROOT/'bull_bear_screen_results_20261130.json').write_text(json.dumps(report,indent=2));print('DONE',len(side_rows),len(rows),len(valid),[(r['base'],r['buy'],r['sell'],[x['balance'] for x in r['phase_a']],[x['baskets'] for x in r['phase_a']]) for r in chosen],flush=True)
if __name__=='__main__':main()
