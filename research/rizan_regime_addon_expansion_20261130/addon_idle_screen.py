"""Shadow add-on screening in incumbent R12 idle windows, then actual native integration.
Incumbent historical ledger used only to identify exposure at current time; future core entries measured ex post as potential conflicts, never used to admit trades.
Train 2019–22, validation 2023–Nov 2026. M1 approximate, fixed incumbent ledger is NOT native portfolio result.
"""
from regime_expansion import ROOT,DT,T,START,MID,END,read,aligned,build as regime_build
from smc_session_screen import build as smc_build
from numba import njit
import numpy as np,pandas as pd,json,gzip,hashlib,itertools,time
SPLIT=T('2023-01-01');VEC=[(.35,2.,60),(.75,3.,120),(1.25,4.,240),(.75,5.,480)];NATIVE=[(0,1,1),(1,2,2),(2,3,3),(1,4,4)]
@njit
def test(a,co,b,e,core_starts,daily,risk):
 off=7+(co-1)*10;bal=100.;peak=100.;dd=0.;busy=-1.;day=-1;count=0;n=0;wins=0;gp=0.;gl=0.;conflicts=0;returns=0.;annual=np.zeros(8);mins=np.zeros(8)
 for r in a:
  t=r[0];x=r[off+1];p=r[off+4]/r[off+7];lo=r[off+5]/r[off+7];hi=r[off+6]/r[off+7]
  if t<b or t>=e or x>=e or t<=busy:continue
  ddnow=1-bal/peak;rr=risk*(.5 if ddnow>.25 else 1.)
  if dd>=.6:break
  d=int(t)//1440
  if d!=day:day=d;count=0
  if count>=daily:continue
  i=np.searchsorted(core_starts,t,side='right');conflicts+=i<len(core_starts) and core_starts[i]<=x
  q=bal*rr;peak=max(peak,bal+q*hi);dd=max(dd,1-(bal+q*lo)/peak);v=q*p;bal+=v;peak=max(peak,bal);dd=max(dd,1-bal/peak);busy=x+(60 if v<0 else 5);n+=1;count+=1;wins+=v>0;gp+=max(v,0);gl+=max(-v,0);returns+=p
  if bal<=0:break
 return bal,dd*100,n,wins,gp/gl if gl else 0.,conflicts,returns

def pack(r):return dict(balance=r[0],dd_proxy=r[1],baskets=r[2],win_pct=100*r[3]/max(1,r[2]),pf=r[4],conflicts=r[5],conflict_pct=100*r[5]/max(1,r[2]),sum_R=r[6],mean_R=r[6]/max(1,r[2]))

def main():
 st=time.monotonic();x=json.load(gzip.open(ROOT/'smc250_r12_cost1_verified.json.gz','rt'));ledger=x['ledger'];core=np.array(sorted([(pd.Timestamp(l['Entry']).value//60_000_000_000,pd.Timestamp(l['Exit']).value//60_000_000_000) for l in ledger if l['AcceptedChildren']>0 and l['Entry']>='2019']),dtype=np.int64);starts=core[:,0];ends=np.maximum.accumulate(core[:,1]);rows=[];store={}
 def idle(v):
  j=np.searchsorted(starts,v[:,0],side='right')-1;return v[(j<0)|(ends[np.maximum(j,0)]<v[:,0])]
 def eval(v,b,e,daily,risk):return [pack(test(v,co,b,e,starts,daily,risk)) for co in [1,2]]
 def rank(z):
  a=z['train'];b=min(v['balance'] for v in a);n=min(v['baskets'] for v in a);dd=max(v['dd_proxy'] for v in a);cf=max(v['conflict_pct'] for v in a)
  return b if b>100 and n>=96 and dd<55 and cf<20 else -1.
 for sym in [0,1]:
  d=read(sym);d=d[d.index>=pd.Timestamp('2018-01-01',tz='UTC')];t=d.index.asi8//60_000_000_000;raw={('smc',*k):v for k,v in smc_build(d,END).items()};raw.update({('regime',*k):v for k,v in regime_build(d,END).items()});o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001)
  for k,a in raw.items():
   if len(a)<100:continue
   for vi,vec in enumerate(VEC):
    v=aligned(a,t,o,h,l,c,sp,sym,vec);v=v[v[:,0]>=MID];v=idle(v);key=(sym,vi,*k);store[key]=v
    for tr,daily,risk in itertools.product([0,2,6] if k[0]=='smc' else [0],[2,4],[.01,.02]):
     va=v[(v[:,5].astype(np.int64)&tr)==tr];z=dict(key=key,tr=tr,daily=daily,risk=risk,train=eval(va,MID,SPLIT,daily,risk));z['score']=rank(z);rows.append(z)
  del d,raw,o,h,l,c,sp,t;print('ADDON',sym,len(rows),round(time.monotonic()-st,1),flush=True)
 rows.sort(key=lambda z:z['score'],reverse=True);selected=[];seen=set();ensembles=[];cache={}
 for z in rows:
  key=tuple(z['key']);dedup=(key,z['tr']);
  if z['score']<0 or dedup in seen:continue
  seen.add(dedup);selected.append(z)
  if len(selected)>=24:break
 for vi in range(len(VEC)):
  mods=[];seen=set()
  for z in rows:
   k=tuple(z['key']);
   if k[1]!=vi or z['score']<0 or k in seen:continue
   seen.add(k);mods.append([k,z['tr']])
  for n in [2,4,8,12]:
   if len(mods)<n:continue
   parts=[store[k][(store[k][:,5].astype(np.int64)&tr)==tr] for k,tr in mods[:n]];a=np.concatenate(parts);a=a[np.argsort(a[:,0],kind='stable')];a=a[np.r_[True,a[1:,0]!=a[:-1,0]]];cache[vi,n]=a
   for daily,risk in itertools.product([2,4],[.01,.02]):
    z=dict(key=['ensemble',vi,n],modules=mods[:n],tr=0,daily=daily,risk=risk,train=eval(a,MID,SPLIT,daily,risk));z['score']=rank(z);ensembles.append(z)
 ensembles.sort(key=lambda z:z['score'],reverse=True);seen=set()
 for z in ensembles:
  k=tuple(z['key']);
  if z['score']<0 or k in seen:continue
  seen.add(k);selected.append(z)
  if len(seen)>=8:break
 for z in selected:
  k=tuple(z['key']);v=cache[k[1:]] if k[0]=='ensemble' else store[k][(store[k][:,5].astype(np.int64)&z['tr'])==z['tr']];z['validation']=eval(v,SPLIT,END,z['daily'],z['risk']);z['full_shadow']=eval(v,MID,END,z['daily'],z['risk'])
 valid=[z for z in selected if all(x['balance']>100 and x['dd_proxy']<60 and x['conflict_pct']<20 for x in z['validation'])];valid.sort(key=lambda z:(min(x['baskets'] for x in z['full_shadow']),min(x['balance'] for x in z['full_shadow'])),reverse=True);chosen=valid[:3];print('ADDON_VALID',len(valid),[(z['key'],[x['balance'] for x in z['validation']],[x['baskets'] for x in z['full_shadow']]) for z in chosen],flush=True)
 # Build native signal tapes from raw features, NOT incumbent filtered timestamps: native host decides idle at runtime.
 baseprofile=json.loads((ROOT/'native_runs/core2012/smc_hybrid_b1/profiles.json').read_text())[0];profiles=[];allparts={}
 for sym in [0,1]:
  d=read(sym);d=d[d.index>=pd.Timestamp('2018-01-01',tz='UTC')];t=d.index.asi8//60_000_000_000;raw={('smc',*k):v for k,v in smc_build(d,END).items()};raw.update({('regime',*k):v for k,v in regime_build(d,END).items()})
  for z in chosen:
   key=tuple(z['key']);mods=z.get('modules',[[key,z['tr']]]);parts=[]
   for k,tr in mods:
    if k[0]!=sym:continue
    a=raw[tuple(k[2:])];a=a[(a[:,4].astype(np.int64)&tr)==tr];b=np.zeros(len(a),dtype=DT);b['t']=t[a[:,0].astype(np.int64)];b['symbol']=sym;b['side']=a[:,1];b['atr']=a[:,2];b['anchor']=a[:,3];b['trend']=1;parts.append(b[b['t']>=MID])
   a=np.concatenate(parts) if parts else np.empty(0,dtype=DT);a=a[np.argsort(a['t'],kind='stable')];a=a[np.r_[True,a['t'][1:]!=a['t'][:-1]]] if len(a) else a;allparts[key,sym]=a
  del d,raw,t
 for i,z in enumerate(chosen):
  key=tuple(z['key']);base=8000+i;z['base']=base;z['tapes']={}
  for sym in [0,1]:
   a=allparts[key,sym];p=ROOT/'native_seed'/f'base{base}_symbol{sym}.bin';a.tofile(p);z['tapes'][str(sym)]=dict(n=len(a),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
  sl,tp,hold=NATIVE[key[1]];p={**baseprofile};p['Id']=f'R12_IDLE_ADDON_{base}';p['Addon']=dict(Base=base,Sl=sl,Tp=tp,Hold=hold,Trend=0,Session=0,Risk=0,Universe=4,Day=1 if z['daily']==2 else 2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e15);profiles.append(p)
 for co in [1,2]:
  p=ROOT/'native_runs'/'idle_addon'/f'b{co}';p.mkdir(parents=True,exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2))
 report=dict(classification='SHADOW_M1_IDLE_SCREEN_NOT_NATIVE',configurations=len(rows)+len(ensembles),training_qualified=sum(z['score']>0 for z in rows+ensembles),selected=selected,validated_count=len(valid),chosen=chosen,training='2019-2022',validation='2023-2026',baseline_ledger_sha256=x['sha256'],limitation='Risk-normalized shadow return, no lot/margin and incumbent changes. Addon entry-time idle check causal; future core conflicts ex post. Native risk minimum 2%, profiles built at 2%, not 1%. No independent OOS.',elapsed_seconds=time.monotonic()-st);(ROOT/'addon_idle_results.json').write_text(json.dumps(report,indent=2));print('ADDON_DONE',report['configurations'],len(valid),flush=True)
if __name__=='__main__':main()
