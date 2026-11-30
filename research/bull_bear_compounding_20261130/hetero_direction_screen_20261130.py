"""Per-module directional vectors, optional causal drawdown risk guard, M5/M10 extra alpha.
Proxy M1 stop-first screening; native overlay validation required. Reused validation not pristine OOS.
"""
import numpy as np,pandas as pd,itertools,json,hashlib,time
from numba import njit
from regime_expansion import ROOT,DT,START,SPLIT,MID,aligned,evaluate
from r1_seed_research import agg,pack
from robust_direction_router_20261130 import raw_groups
from bull_bear_expansion_20261130 import merge,rank
VECS=[(1.25,8.,480),(1.25,5.,240),(.75,4.,240),(.75,3.,120),(.35,3.,60)]
NATIVE=[(2,5,4),(2,4,3),(1,3,3),(1,2,2),(0,2,1)]
RISK=[.02,.03,.04,.05]

@njit
def sim(a,co,risks,daylim,b,e,guard):
 bal=100.;peak=100.;dd=0.;busy=-1;day=-1;count=0;n=0;wins=0;gain=0.;loss=0.;skip=0;minbal=100.;day125=-1.;off=7+(co-1)*10
 for row in a:
  t=row[0];sym=int(row[1]);x=row[off+1];p=row[off+4];lo=row[off+5];hi=row[off+6];per=row[off+7];entry=row[off+8];ec=row[off+9];m=int(row[6]);rr=risks[m]
  if t<b or t>=e or x>=e or t<=busy or rr<=0:continue
  if int(t)//1440!=day:day=int(t)//1440;count=0
  if count>=daylim:continue
  if dd>=.60:break
  if guard>0 and 1-bal/peak>=guard:rr*=.5
  step=1000. if sym==0 else 1.;cap=2e6 if sym==0 else 2000.
  q=np.floor(min(bal*rr/(per+rr*ec),bal*.5/(entry/200+.5*ec),cap)/step)*step
  if q<step:skip+=1;continue
  peak=max(peak,bal+q*hi);dd=max(dd,1-(bal+q*lo)/peak);v=q*p;bal+=v;peak=max(peak,bal);dd=max(dd,1-bal/peak);busy=x+(60 if v<0 else 5);n+=1;count+=1;wins+=v>0;gain+=max(v,0.);loss+=max(-v,0.);minbal=min(minbal,bal)
  if day125<0 and bal>=125:day125=(x-b)/1440
  if bal<=0:break
 return bal,dd*100,n,wins,gain,loss,skip,day125,minbal

def calc(a,rs,day,guard,b,e):return [pack(sim(a,co,rs,day,b,e,guard)) for co in [1,2]]

def low_tf(d,cut):
 t=d.index.asi8//60_000_000_000;out={};h4=agg(d,240);h4['strength']=(h4.close.ewm(span=20,adjust=False).mean()-h4.close.ewm(span=80,adjust=False).mean())/h4.atr;h4['vol']=h4.atr/h4.atr.shift().rolling(60,min_periods=40).median();h4.index+=pd.Timedelta(hours=4)
 for tf in [5,10,15]:
  h=agg(d,tf);a=h.atr;at=h.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);j=h4.index.get_indexer(at,method='pad');k=np.maximum(j,0);age=(at.asi8-h4.index.asi8[k])/60e9;st=h4.strength.to_numpy()[k];vol=h4.vol.to_numpy()[k];common=(h['count'].to_numpy()==tf)&(tm>=START)&(tm<cut)&(at.dayofweek<5)&(at.hour>=7)&(at.hour<16)&(ix<len(t))&(t[safe]==tm)&(j>=80)&(age>=0)&(age<=480)&(h4['count'].to_numpy()[k]==240)&np.isfinite(st)&np.isfinite(vol)&(np.arange(len(h))>=160)&(a.to_numpy()>0);body=h.close-h.open;cp=(h.close-h.low)/(h.high-h.low).replace(0,np.nan);av=a.shift().rolling(60,min_periods=50).median()
  for side,lb in itertools.product([1,-1],[12,32]):
   top=h.high.shift().rolling(lb).max();bot=h.low.shift().rolling(lb).min();boundary=top if side==1 else bot;breakout=(side*(h.close-boundary)>.05*a)&(side*body>.65*a)&(a.shift()<.85*av);sweep=((h.low<bot)&(h.close>bot)&(cp>.7) if side==1 else (h.high>top)&(h.close<top)&(cp<.3))&(side*body>0);prior=boundary.where(breakout).shift().ffill(limit=3);retest=((h.low<=prior+.15*a) if side==1 else (h.high>=prior-.15*a))&(side*(h.close-prior)>.05*a)&(side*body>0)
   for fam,test,mode in [('break',breakout,'trend'),('retest',retest,'trend'),('sweep',sweep,'trend'),('sweep',sweep,'range')]:
    gate=(side*st>.7)&(vol<1.7) if mode=='trend' else (abs(st)<.7)&(vol<1.4);q=np.flatnonzero(common&gate&test.to_numpy());anchor=(h.low-.03*a if side==1 else h.high+.03*a).to_numpy()[q];out[(tf,side,lb,fam,mode)]=np.column_stack([ix[q],np.full(len(q),side),a.to_numpy()[q],anchor,np.ones(len(q))])
 return out

def read(sym):
 d=pd.read_csv(ROOT/'native_phase_a_inputs'/f'{["eur","xau"][sym]}_2012_2026.csv',usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []));d.index=pd.to_datetime(d.pop('timestamp'),utc=True,format='mixed');return d

def main():
 start=time.monotonic();raw=raw_groups();base=raw.pop('base');groups={'base_buy':base[base['side']==1],'base_sell':base[base['side']==-1],**raw};names=list(groups);mid={k:i+1 for i,k in enumerate(names)};store={};low={};checks=[]
 for sym in [1,0]:
  d=read(sym);t=d.index.asi8//60_000_000_000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001)
  for k,v in groups.items():
   if not len(v) or v['symbol'][0]!=sym:continue
   ix=np.searchsorted(t,v['t']);assert np.array_equal(t[ix],v['t']);a=np.column_stack([ix,v['side'],v['atr'],v['anchor'],v['trend']]);
   for vi,vec in enumerate(VECS):
    z=aligned(a,t,o,h,l,c,sp,sym,vec);z[:,6]=mid[k];store[mid[k],vi]=merge(z)
  a=low_tf(d,MID);pre=low_tf(d[d.index<pd.Timestamp(SPLIT,unit='m',tz='UTC')],SPLIT);si=np.searchsorted(t,SPLIT)
  for k,v in a.items():assert np.array_equal(v[v[:,0]<si],pre[k]),(sym,k)
  checks.append(dict(symbol=sym,families=len(a),prefix_signals=sum(map(len,pre.values()))));del pre
  for k,v in a.items():
   if len(v)<90:continue
   for vi in [0,1,2,3,4]:
    z=aligned(v,t,o,h,l,c,sp,sym,VECS[vi]);z=merge(z)
    if len(z)>=90:low[sym,k,vi]=z
  del d,t,o,h,l,c,sp,a;print('LOW_TF_BUILT',sym,len(low),round(time.monotonic()-start,1),flush=True)
 # Baseline 7510 composition, but grouped. Module-specific native profiles may choose different vectors.
 mandatory=[mid[k] for k in ['base_buy','base_sell','eur_buy_sweep','eur_buy_break','xau_sell_retest']];n0=len(names)+1;rs=np.zeros(n0+8);rs[mandatory]=.04;inc=merge(*[store[m,0] for m in mandatory]);base_train=calc(inc,rs,4,0,START,SPLIT);nb=min(x['baskets'] for x in base_train);scores=[]
 for key,v in low.items():
  z=v.copy();z[:,6]=n0;rr=rs.copy();rr[n0]=.02;train=calc(merge(inc,z),rr,4,0,START,SPLIT);sc=rank(train,nb);scores.append(dict(key=key,score=sc,train=train))
 scores.sort(key=lambda x:x['score'],reverse=True);used=set();fast=[]
 for side in [1,-1]:
  for z in scores:
   sym,key,vi=z['key'];ident=(sym,key)
   if key[1]!=side or z['score']<0 or ident in used:continue
   used.add(ident);idx=n0+len(fast);v=low[sym,key,vi].copy();v[:,6]=idx;store[idx,vi]=v;names.append(f'FAST_{sym}_{key}');fast.append({'id':idx,'key':z['key'],'vi':vi,'train':z['train']});
   if sum(x['key'][1][1]==side for x in fast)>=2:break
 print('FAST_PICK',[(z['id'],z['key'],[x['baskets'] for x in z['train']]) for z in fast],flush=True)
 available={m:sorted(vi for mm,vi in store if mm==m) for m in range(1,len(names)+1)};rng=np.random.default_rng(20261130);rows=[];seen=set()
 for i in range(4000):
  choices=[];rr=np.zeros(len(names)+1);parts=[]
  for m in range(1,len(names)+1):
   if m not in mandatory and rng.random()<.35:continue
   vi=0 if i<40 and 0 in available[m] else int(rng.choice(available[m],p=None));risk=float(rng.choice(RISK[:2] if m>=n0 else RISK));choices.append([m,vi,risk]);rr[m]=risk;parts.append(store[m,vi])
  day=int(rng.choice([2,4]));guard=float(rng.choice([0.,.25,.35]));key=(tuple(tuple(x) for x in choices),day,guard)
  if key in seen:continue
  seen.add(key);a=merge(*parts);z=calc(a,rr,day,guard,START,SPLIT);sc=rank(z,nb);rows.append(dict(modules=choices,day=day,guard=guard,train=z,score=sc))
 rows.sort(key=lambda z:z['score'],reverse=True);sel=[]
 # Include frequency-oriented training candidates alongside growth-oriented ones.
 eligible=[r for r in rows if r['score']>0];freq=sorted(eligible,key=lambda r:min(x['baskets'] for x in r['train']),reverse=True);unique=set()
 for z in eligible[:45]+freq[:25]:
  ident=str((z['modules'],z['day'],z['guard']))
  if ident in unique:continue
  unique.add(ident);rr=np.zeros(len(names)+1);parts=[]
  for m,vi,r in z['modules']:rr[m]=r;parts.append(store[m,vi])
  a=merge(*parts);z['validation']=calc(a,rr,z['day'],z['guard'],SPLIT,MID);z['phase_a']=calc(a,rr,z['day'],z['guard'],START,MID);sel.append(z)
 valid=[z for z in sel if all(x['balance']>100 and x['dd_proxy_pct']<60 for x in z['validation']+z['phase_a'])];valid.sort(key=lambda z:rank(z['phase_a'],276),reverse=True);chosen=valid[:2];freqvalid=sorted(valid,key=lambda z:min(x['baskets'] for x in z['phase_a']),reverse=True)
 for z in freqvalid:
  if z not in chosen:chosen.append(z);break
 baseprofile=json.loads((ROOT/'native_runs/bull_bear_refine_b1/profiles.json').read_text())[0];profiles=[dict(baseprofile,Id='MODULE_OVERLAY_LEGACY_7510')]
 for i,z in enumerate(chosen):
  bid=7700+i;parts=[store[m,vi] for m,vi,_ in z['modules']];a=merge(*parts);syms=sorted(set(a[:,1].astype(int)));z['base']=bid;z['tapes']={};mods=[]
  for m,vi,risk in z['modules']:
   sl,tp,hold=NATIVE[vi];mods.append(dict(Id=m,Sl=sl,Tp=tp,Hold=hold,Risk=RISK.index(risk)))
  for sym in syms:
   v=a[a[:,1]==sym];p=np.zeros(len(v),dtype=DT);p['t']=v[:,0];p['symbol']=sym;p['side']=v[:,2];p['atr']=v[:,3];p['anchor']=v[:,4];p['trend']=1+(v[:,6].astype(np.int32)<<8);path=ROOT/'native_seed'/f'base{bid}_symbol{sym}.bin';p.tofile(path);z['tapes'][str(sym)]={'rows':len(p),'sha256':hashlib.sha256(p.tobytes()).hexdigest()}
  profiles.append(dict(baseprofile,Id=f'HETERO_{bid}',Seed=dict(baseprofile['Seed'],Base=bid,Universe=4 if len(syms)==2 else 2 if syms==[1] else 1,Modules=mods,GuardStart=z['guard'],GuardFactor=.5,Day=1 if z['day']==2 else 2)))
 for co in [1,2]:
  dest=ROOT/'native_runs'/f'bull_bear_hetero_b{co}';dest.mkdir(exist_ok=True);(dest/'profiles.json').write_text(json.dumps(profiles,indent=2))
 report=dict(classification='M1_PROXY_NOT_NATIVE',method='Separate module stops, targets, holding duration and risk; 5/10/15-min incremental signals; no future regime; training 2012–15, reused 2016–18 validation. Current peak guard optional. Native module overlay required.',prefix=checks,low_tf_configs=len(scores),fast=fast,heterogeneous_configs=len(rows),valid_count=len(valid),module_names={str(i+1):n for i,n in enumerate(names)},chosen=chosen,finalists=sel,training=rows,elapsed=time.monotonic()-start);(ROOT/'hetero_direction_screen_results.json').write_text(json.dumps(report,indent=2));print('HETERO_DONE',len(scores),len(rows),len(valid),[(z['base'],[x['balance'] for x in z['phase_a']],[x['baskets'] for x in z['phase_a']]) for z in chosen],flush=True)
if __name__=='__main__':main()
