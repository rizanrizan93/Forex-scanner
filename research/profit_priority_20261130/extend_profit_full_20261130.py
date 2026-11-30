"""Causal full-period tape extension; require exact phase-A prefix. Research only.
No calendar cutoff or outcome-dependent selection at runtime; same family/parameters through 2026."""
from pathlib import Path
import numpy as np,pandas as pd,json,hashlib,time
from regime_expansion import ROOT,DT,START,MID,END,aligned
from bull_bear_expansion_20261130 import generate,merge
from hetero_direction_screen_20261130 import low_tf,VECS as HV
from profit_priority_screen_20261130 import VECS as PV
R=ROOT;seed=R/'native_seed';st=time.monotonic()

def read(sym):
 d=pd.read_csv(R/'native_inputs'/f'{["eur","xau"][sym]}_2012_2026.csv',usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []));d.index=pd.to_datetime(d.pop('timestamp'),utc=True,format='mixed');return d

def pack(v,sym,mod):
 p=np.zeros(len(v),dtype=DT);p['t']=v[:,0];p['symbol']=sym;p['side']=v[:,2];p['atr']=v[:,3];p['anchor']=v[:,4];p['trend']=1+(mod<<8);return p

def align_binary(v,t,o,h,l,c,sp,sym,vec):
 ix=np.searchsorted(t,v['t']);assert np.array_equal(t[ix],v['t']);return aligned(np.column_stack([ix,v['side'],v['atr'],v['anchor'],np.ones(len(v))]),t,o,h,l,c,sp,sym,vec)

def main():
 pool1=json.load(open(R/'profit_priority/modules.json'))['modules'];pool2=json.load(open(R/'profit_priority_pool2/modules.json'))['modules'];hp=json.load(open(R/'hetero_direction_screen_results.json'));hchosen=hp['chosen'][0];names=hp['module_names'];fast={x['id']:x for x in hp['fast']};part1={};store={};base=np.fromfile(seed/'base7401_symbol1.bin',dtype=DT);basekeys=base['t'];groups={'base_buy':base[base['side']==1],'base_sell':base[base['side']==-1]}
 for name,b,sym,side in [('eur_buy_sweep',7600,0,1),('eur_buy_break',7602,0,1),('xau_sell_retest',7602,1,-1),('xau_buy_sweep',7603,1,1),('eur_sell_range',7603,0,-1)]:
  v=np.fromfile(seed/f'base{b}_symbol{sym}.bin',dtype=DT);groups[name]=v[(v['side']==side)&(~np.isin(v['t'],basekeys))]
 for sym in (0,1):
  d=read(sym);t=d.index.asi8//60000000000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001);raw=generate(d,END);fast_raw=low_tf(d,END)
  for j,m in enumerate(pool1):
   if m['sym']!=sym:continue
   k=m['key'];vec=PV[m['vector']]
   if k[0]=='incumbent':v=align_binary(base[base['side']==k[2]],t,o,h,l,c,sp,sym,vec)
   elif k[0]=='main':v=aligned(raw[tuple(k[1:])],t,o,h,l,c,sp,sym,vec)
   else:v=aligned(fast_raw[tuple(k[1:])],t,o,h,l,c,sp,sym,vec)
   part1[j]=pack(v,sym,j+1)
  for mod,vi,risk in hchosen['modules']:
   name=names[str(mod)];vec=HV[vi]
   if name.startswith('FAST_'):
    f=fast[mod];ss,k,vv=f['key'];
    if ss!=sym:continue
    v=merge(aligned(fast_raw[tuple(k)],t,o,h,l,c,sp,sym,vec))
   else:
    z=groups[name]
    if not len(z) or z['symbol'][0]!=sym:continue
    v=merge(align_binary(z,t,o,h,l,c,sp,sym,vec))
   v[:,6]=mod;store[mod]=v
  del d,t,o,h,l,c,sp,raw,fast_raw;print('FULL_GENERATED',sym,round(time.monotonic()-st,1),flush=True)
 a=merge(*[store[m] for m,vi,r in hchosen['modules']]);oldfull={}
 for sym in (0,1):
  v=a[a[:,1]==sym];p=np.zeros(len(v),dtype=DT);p['t']=v[:,0];p['symbol']=sym;p['side']=v[:,2];p['atr']=v[:,3];p['anchor']=v[:,4];p['trend']=1+(v[:,6].astype(np.int32)<<8);old=np.fromfile(seed/f'base7700_symbol{sym}.bin',dtype=DT);assert np.array_equal(p[p['t']<MID],old),('7700 prefix',sym,len(p[p['t']<MID]),len(old));oldfull[sym]=p
 print('7700_PREFIX_EXACT',flush=True)
 # The pool2 model used an extra entry-feasibility filter; regenerate this causal filter on full data.
 part2={}
 for sym in (0,1):
  d=read(sym);t=d.index.asi8//60000000000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001);tape=oldfull[sym]
  for j,m in enumerate(pool2):
   z=tape[(tape['trend']>>8)==m['old_id']];v=align_binary(z,t,o,h,l,c,sp,sym,PV[m['vector']]);p=pack(v,sym,j+1);part2[j,sym]=p
  del d,t,o,h,l,c,sp
 manifest={}
 for folder,source in [('profit_priority',part1),('profit_priority_pool2',part2),('profit_path_stress',part2)]:
  cands=json.load(open(R/folder/'broad_finalists.json'))['chosen']
  for row in cands:
   b=row['base'];dest=b+100;active=[m['Id']-1 for m in row['profile']['Seed']['Modules']];manifest[str(dest)]={'parent':b,'tapes':{}}
   for sym in (0,1):
    parts=[source[j] for j in active if folder=='profit_priority' and int(source[j]['symbol'][0])==sym] if folder=='profit_priority' else [source[j,sym] for j in active]
    if not parts:continue
    p=np.concatenate(parts);p=p[np.lexsort((p['trend'],p['t']))];oldp=seed/f'base{b}_symbol{sym}.bin'
    if not oldp.exists():assert not len(p[p['t']<MID]);continue
    old=np.fromfile(oldp,dtype=DT);assert np.array_equal(p[p['t']<MID],old),('candidate prefix',b,sym,len(p[p['t']<MID]),len(old));out=seed/f'base{dest}_symbol{sym}.bin';p.tofile(out);manifest[str(dest)]['tapes'][str(sym)]={'rows':len(p),'prefix_rows':len(old),'prefix_exact':True,'sha256':hashlib.sha256(p.tobytes()).hexdigest()}
 (R/'profit_full_tape_manifest.json').write_text(json.dumps(manifest,indent=2));print('FULL_TAPES_READY',manifest,flush=True)
if __name__=='__main__':main()
