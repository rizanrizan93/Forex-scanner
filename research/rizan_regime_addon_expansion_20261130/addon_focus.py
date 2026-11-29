"""Recompute three logged shortlist modules after the large shadow screen was killed by memory pressure.
Use exactly archived core occupancy only as historical shadow check; native tape is unfiltered by that ledger.
2019–22 training, 2023–26 historical validation already seen, not independent OOS. No claim of native portfolio profit.
"""
from addon_idle_screen import ROOT,DT,T,MID,END,SPLIT,VEC,NATIVE,aligned,test,pack
from smc_session_screen import build as smc_build
import numpy as np,pandas as pd,json,gzip,hashlib,itertools,time
MODS=[(1,30,'sweep32'),(0,60,'displace32'),(1,15,'compress_break16')]
# Exact shortlists from the previous screen's logged candidates; recompute all trend masks and two daily caps.

def read_late(sym):
 n=['eur_2012_2026.csv','xau_2012_2026.csv'][sym];parts=[]
 for d in pd.read_csv(ROOT/'native_inputs'/n,usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []),chunksize=350000):
  d=d[d.timestamp>='2018-01-01'];
  if len(d):parts.append(d)
 d=pd.concat(parts,ignore_index=True);d.index=pd.to_datetime(d.pop('timestamp'),utc=True);return d

def main():
 x=json.load(gzip.open(ROOT/'smc250_r12_cost1_verified.json.gz','rt'));core=np.array(sorted([(pd.Timestamp(l['Entry']).value//60_000_000_000,pd.Timestamp(l['Exit']).value//60_000_000_000) for l in x['ledger'] if l['AcceptedChildren']>0 and l['Entry']>='2019']),dtype=np.int64);starts=core[:,0];ends=np.maximum.accumulate(core[:,1]);store={};raws={};rows=[]
 def eval(v,b,e,daily):return [pack(test(v,co,b,e,starts,daily,.02)) for co in [1,2]]
 def rank(z):
  tr=z['train'];return min(v['balance'] for v in tr) if max(v['dd_proxy'] for v in tr)<55 and min(v['baskets'] for v in tr)>=48 and max(v['conflict_pct'] for v in tr)<20 else -1
 for sym in [0,1]:
  d=read_late(sym);t=d.index.asi8//60_000_000_000;raw=smc_build(d,END);o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001)
  for k in [k for k in MODS if k[0]==sym]:
   a=raw[k[1:]];v=aligned(a,t,o,h,l,c,sp,sym,VEC[3]);v=v[v[:,0]>=MID];j=np.searchsorted(starts,v[:,0],side='right')-1;v=v[(j<0)|(ends[np.maximum(j,0)]<v[:,0])];b=np.zeros(len(a),dtype=DT);b['t']=t[a[:,0].astype(np.int64)];b['symbol']=sym;b['side']=a[:,1];b['atr']=a[:,2];b['anchor']=a[:,3];b['trend']=a[:,4];raws[k]=b[b['t']>=MID];store[k]=v
   for tr,daily in itertools.product([0,2,6],[2,4]):
    vv=v[(v[:,5].astype(np.int64)&tr)==tr];z=dict(key=k,tr=tr,daily=daily,train=eval(vv,MID,SPLIT,daily));z['score']=rank(z);rows.append(z)
  del d,raw,o,h,l,c,sp,t
 best=[]
 for k in MODS:
  z=max([z for z in rows if z['key']==k],key=rank);best.append(z)
 candidates=best.copy()
 for inds in [(0,1),(0,2),(1,2),(0,1,2)]:
  for daily in [2,4]:
   parts=[store[best[i]['key']][(store[best[i]['key']][:,5].astype(np.int64)&best[i]['tr'])==best[i]['tr']] for i in inds];v=np.concatenate(parts);v=v[np.argsort(v[:,0],kind='stable')];v=v[np.r_[True,v[1:,0]!=v[:-1,0]]];z=dict(key=['union',*inds],mods=[[best[i]['key'],best[i]['tr']] for i in inds],tr=0,daily=daily,train=eval(v,MID,SPLIT,daily));z['score']=rank(z);candidates.append(z)
 for z in candidates:
  mods=z.get('mods',[[z['key'],z['tr']]]);parts=[store[tuple(k)][(store[tuple(k)][:,5].astype(np.int64)&tr)==tr] for k,tr in mods];v=np.concatenate(parts);v=v[np.argsort(v[:,0],kind='stable')];v=v[np.r_[True,v[1:,0]!=v[:-1,0]]];z['validation']=eval(v,SPLIT,END,z['daily']);z['full_shadow']=eval(v,MID,END,z['daily'])
 valid=[z for z in candidates if z['score']>100 and all(v['balance']>100 and v['dd_proxy']<60 and v['conflict_pct']<20 for v in z['validation'])];valid.sort(key=lambda z:(min(v['baskets'] for v in z['full_shadow']),min(v['balance'] for v in z['full_shadow'])),reverse=True);profiles=[];chosen=valid[:2];p0=json.loads((ROOT/'native_runs/core2012/wide1250_full_b1/profiles.json').read_text())[0]
 for i,z in enumerate(chosen):
  base=8100+i;mods=z.get('mods',[[z['key'],z['tr']]]);z['base']=base;z['tape_hashes']={}
  for sym in [0,1]:
   parts=[raws[tuple(k)][(raws[tuple(k)]['trend']&tr)==tr] for k,tr in mods if k[0]==sym];b=np.concatenate(parts) if parts else np.empty(0,dtype=DT);b=b[np.argsort(b['t'],kind='stable')];b=b[np.r_[True,b['t'][1:]!=b['t'][:-1]]] if len(b) else b;p=ROOT/'native_seed'/f'base{base}_symbol{sym}.bin';b.tofile(p);z['tape_hashes'][str(sym)]=dict(rows=len(b),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
  p={**p0};p['Id']=f'WIDE1250_ADDON_{base}';p['Addon']=dict(Base=base,Sl=1,Tp=4,Hold=4,Trend=0,Session=0,Risk=0,Universe=4,Day=1 if z['daily']==2 else 2,Threshold=3,Direction=0,SeedOnly=True,HandoffEquity=1e15);profiles.append(p)
 for co in [1,2]:
  p=ROOT/'native_runs/core2012'/f'wide_focus_addon_b{co}';p.mkdir(exist_ok=True);(p/'profiles.json').write_text(json.dumps(profiles,indent=2))
 report=dict(classification='M1_SHADOW_ADDON_NOT_NATIVE',configurations=len(rows)+8,selected=candidates,valid_count=len(valid),chosen=chosen,method='Recompute logged shortlist, fixed 2% shadow risk (guard reduces it), 2019-22 rank, 2023-26 validation, fixed incumbent occupancy not portfolio result. Native tape contains only causal signals after 2019.')
 (ROOT/'addon_focus_results.json').write_text(json.dumps(report,indent=2));print('FOCUS',len(valid),[(z['key'],[v['balance'] for v in z['validation']],[v['baskets'] for v in z['full_shadow']]) for z in chosen],flush=True)
if __name__=='__main__':main()
