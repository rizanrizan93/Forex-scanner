"""Robust directional union and causal side/module selector. Native tape-only promotion.
M1 proxy ranking on 2012-15, reused 2016-18 validation, no claim independent holdout.
All features are from prior closed candles; module gates use only strictly settled shadow returns.
"""
import numpy as np,pandas as pd,itertools,json,hashlib,time
from regime_expansion import ROOT,DT,START,SPLIT,MID,aligned,evaluate
from regime_router_screen_20261130 import regime,conditional_score
from bull_bear_expansion_20261130 import merge,rank
VECTORS=[(1.25,8.,480),(1.25,5.,240),(.75,4.,240),(1.25,5.,480),(.75,5.,480)]
NATIVE=[(2,5,4),(2,4,3),(1,3,3),(2,4,4),(1,4,4)]
GROUPS={'base':(7201,None,None),'eur_buy_sweep':(7500,0,1),'eur_buy_break':(7502,0,1),'xau_sell_retest':(7502,1,-1),'xau_buy_sweep':(7503,1,1),'eur_sell_range':(7503,0,-1)}

def raw_groups():
 seed=ROOT/'native_seed';base=np.fromfile(seed/'base7201_symbol1.bin',dtype=DT);base=base[base['t']<MID];out={'base':base};keys=base['t']
 for k,(b,s,side) in GROUPS.items():
  if k=='base':continue
  a=np.fromfile(seed/f'base{b}_symbol{s}.bin',dtype=DT);out[k]=a[(a['side']==side)&(~np.isin(a['t'],keys))]
 return out

def build_tapes(raw):
 store={i:{} for i in range(len(VECTORS))};reg={};checks=[]
 for sym,name in [(0,'eur'),(1,'xau')]:
  d=pd.read_csv(ROOT/'native_phase_a_inputs'/f'{name}_2012_2026.csv',usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []));d.index=pd.to_datetime(d.pop('timestamp'),utc=True,format='mixed');t=d.index.asi8//60_000_000_000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001)
  for k,v in raw.items():
   if not len(v) or v['symbol'][0]!=sym:continue
   ix=np.searchsorted(t,v['t']);assert np.array_equal(t[ix],v['t']);a=np.column_stack([ix,v['side'],v['atr'],v['anchor'],v['trend']]);
   for vi,vec in enumerate(VECTORS):
    z=aligned(a,t,o,h,l,c,sp,sym,vec);z=z[np.argsort(z[:,0],kind='stable')];rg=regime(d,z[:,0]);store[vi][k]=z;reg[vi,k]=rg
    # Recalculate conditional scores on a prefix; discard shadow outcomes not settled at the cut.
    if vi==0 and k!='base':
     for look in [365,730]:
      full=conditional_score(z,rg,look,8);cut=(z[:,0]<SPLIT);zz=z[cut].copy();rr=rg[cut];assert np.allclose(full[0][cut],conditional_score(zz,rr,look,8)[0],equal_nan=True,rtol=0,atol=1e-8),(k,look)
     checks.append(dict(module=k,prefix_rows=int((z[:,0]<SPLIT).sum()),scores_identical=True))
  del d,t,o,h,l,c,sp
 return store,reg,checks

def main():
 st=time.monotonic();raw=raw_groups();store,reg,checks=build_tapes(raw);mods=list(GROUPS)[1:];rows=[];tapes={};base_train=evaluate(store[0]['base'],.05,2,START,SPLIT);nb=min(x['baskets'] for x in base_train)
 for vi in range(len(VECTORS)):
  s=store[vi]
  # Static subsets, with distinct side-specific modules. Baseline always retained.
  for mask in range(1,1<<len(mods)):
   active=[m for i,m in enumerate(mods) if mask>>i&1];key=('static',vi,mask);tapes[key]=merge(s['base'],*[s[m] for m in active])
  for look,shrink in itertools.product([365,730],[8,20]):
   score={m:conditional_score(s[m],reg[vi,m],look,shrink) for m in mods}
   for nmin,edge in itertools.product([5,10,20],[0.,.05,.15]):
    selected=[]
    for m in mods:
     sc,rn,pn=score[m];keep=(pn>=nmin)&(sc>=edge)&(reg[vi,m]>=0)&(reg[vi,m]!=3);selected.append(s[m][keep])
    key=('router',vi,look,shrink,nmin,edge);tapes[key]=merge(s['base'],*selected)
 for key,a in tapes.items():
  for risk,day in itertools.product([.03,.04,.05],[2,4]):
   z=evaluate(a,risk,day,START,SPLIT);sc=rank(z,nb);rows.append(dict(key=key,risk=risk,day=day,train=z,score=sc))
 rows.sort(key=lambda z:z['score'],reverse=True);sel=[];seen=set()
 for z in rows:
  key=tuple(z['key']);dedup=(key,z['risk'])
  if z['score']<0 or dedup in seen:continue
  seen.add(dedup);a=tapes[key];z['validation']=evaluate(a,z['risk'],z['day'],SPLIT,MID);z['phase_a']=evaluate(a,z['risk'],z['day'],START,MID);sel.append(z)
  if len(sel)>=60:break
 valid=[z for z in sel if all(x['balance']>100 and x['dd_proxy_pct']<60 for x in z['validation']+z['phase_a'])];valid.sort(key=lambda z:rank(z['phase_a'],276),reverse=True)
 # Ensure both static and dynamic alternatives are represented if positive validation.
 chosen=[];seen=set()
 for typ in ['static','router']:
  for z in valid:
   if z['key'][0]!=typ or tuple(z['key']) in seen:continue
   chosen.append(z);seen.add(tuple(z['key']));break
 for z in valid:
  if len(chosen)>=4:break
  if tuple(z['key']) in seen:continue
  seen.add(tuple(z['key']));chosen.append(z)
 baseprofile=json.loads((ROOT/'native_runs/bull_bear_b1/profiles.json').read_text())[2];profiles=[]
 for i,z in enumerate(chosen):
  a=tapes[tuple(z['key'])];bid=7520+i;z['base']=bid;z['tapes']={};syms=sorted(set(a[:,1].astype(int)))
  for sym in syms:
   v=a[a[:,1]==sym];p=np.zeros(len(v),dtype=DT);p['t']=v[:,0];p['symbol']=sym;p['side']=v[:,2];p['atr']=v[:,3];p['anchor']=v[:,4];p['trend']=1;path=ROOT/'native_seed'/f'base{bid}_symbol{sym}.bin';p.tofile(path);z['tapes'][str(sym)]={'rows':len(p),'sha256':hashlib.sha256(p.tobytes()).hexdigest()}
  sl,tp,hold=NATIVE[z['key'][1]];profiles.append(dict(baseprofile,Id=f'ROBUST_{bid}',Seed=dict(baseprofile['Seed'],Base=bid,Universe=4 if len(syms)==2 else 2 if syms==[1] else 1,Sl=sl,Tp=tp,Hold=hold,Risk=[.02,.03,.04,.05].index(z['risk']),Day=1 if z['day']==2 else 2)))
 for co in [1,2]:
  p=ROOT/'native_runs'/f'bull_bear_router_b{co}';p.mkdir(exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2))
 report=dict(classification='M1_SCREEN_NOT_NATIVE',method='Static module subset or causal trailing shadow-performance router; settled virtual labels only, 5 common native execution vectors, training ranking and reused validation, no independent OOS.',configurations=len(rows),prefix_checks=checks,group_rows={k:len(v) for k,v in raw.items()},validated_count=len(valid),chosen=chosen,finalists=sel,training=rows,elapsed=time.monotonic()-st);(ROOT/'robust_direction_router_results.json').write_text(json.dumps(report,indent=2));print('ROUTER_DONE',len(rows),len(valid),[(z['base'],z['key'],[v['balance'] for v in z['phase_a']],[v['baskets'] for v in z['phase_a']]) for z in chosen],flush=True)
if __name__=='__main__':main()
