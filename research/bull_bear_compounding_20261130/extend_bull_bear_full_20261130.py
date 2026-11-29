"""Extend selected phase-A modules into the full exact dataset without using later returns.
Exact byte prefix required against each native phase-A tape; no time-year selection.
No live data or orders. New IDs = old IDs + 100 for 7500–7513."""
from pathlib import Path
import numpy as np,pandas as pd,json,hashlib,time
from regime_expansion import ROOT,DT,START,MID,END,aligned
from bull_bear_expansion_20261130 import generate,merge,VEC
R=ROOT;seed=R/'native_seed';screen=json.loads((R/'bull_bear_screen_results_20261130.json').read_text());picked=screen['chosen'];full={};phasebase=np.fromfile(seed/'base7201_symbol1.bin',dtype=DT);fullbase=np.fromfile(seed/'base7401_symbol1.bin',dtype=DT);assert np.array_equal(fullbase[fullbase['t']<MID],phasebase)

def convert(v,sym):
 p=np.zeros(len(v),dtype=DT);p['t']=v[:,0];p['symbol']=sym;p['side']=v[:,2];p['atr']=v[:,3];p['anchor']=v[:,4];p['trend']=1;return p

def read(sym):
 d=pd.read_csv(R/'native_inputs'/(['eur_2012_2026.csv','xau_2012_2026.csv'][sym]),usecols=['timestamp','open','high','low','close']+(['spread'] if sym else []));d.index=pd.to_datetime(d.pop('timestamp'),utc=True,format='mixed');return d

def main():
 tm=time.monotonic();keys={tuple(z[k]) for z in picked for k in ['buy','sell'] if z[k] is not None};store={};base=None
 for sym in [1,0]:
  d=read(sym);t=d.index.asi8//60_000_000_000;o,h,l,c=[d[k].to_numpy() for k in ['open','high','low','close']];sp=np.maximum(d.spread.to_numpy(),0) if sym else np.full(len(t),.00001)
  if sym==1:
   p=fullbase;ix=np.searchsorted(t,p['t']);assert np.array_equal(t[ix],p['t']);base=aligned(np.column_stack([ix,p['side'],p['atr'],p['anchor'],p['trend']]),t,o,h,l,c,sp,sym,VEC);base=merge(base)
  raw=generate(d,END)
  for key in keys:
   if key[0]!=sym:continue
   a=raw[key[1:]];v=aligned(a,t,o,h,l,c,sp,sym,VEC);store[key]=merge(v)
  del d,raw,t,o,h,l,c,sp;print('FULL_GENERATED',sym,round(time.monotonic()-tm,1),flush=True)
 manifest={};all_full={}
 for z in picked:
  b=z['base'];a=merge(base,*[store[tuple(z[k])] for k in ['buy','sell'] if z[k] is not None]);parts=[];manifest[str(b+100)]={'parent':b,'tapes':{}}
  for sym in [0,1]:
   p=convert(a[a[:,1]==sym],sym);old=np.fromfile(seed/f'base{b}_symbol{sym}.bin',dtype=DT);assert np.array_equal(p[p['t']<MID],old),(b,sym,len(old),len(p[p['t']<MID]));p.tofile(seed/f'base{b+100}_symbol{sym}.bin');manifest[str(b+100)]['tapes'][str(sym)]={'rows':len(p),'prefix_rows':len(old),'prefix_exact':True,'sha256':hashlib.sha256(p.tobytes()).hexdigest()};parts.append(p)
  all_full[b]=np.concatenate(parts)
 for b,desc in json.loads((R/'native_union_refine_manifest.json').read_text()).items():
  b=int(b);parts=[all_full[p] if s==0 else all_full[p][all_full[p]['side']==s] for p,s in desc['parents']];p=np.concatenate(parts);p=p[np.argsort(p['t'],kind='stable')];p=p[np.r_[True,p['t'][1:]!=p['t'][:-1]]];manifest[str(b+100)]={'parent':b,'tapes':{}}
  for sym in [0,1]:
   a=p[p['symbol']==sym];old=np.fromfile(seed/f'base{b}_symbol{sym}.bin',dtype=DT);assert np.array_equal(a[a['t']<MID],old),(b,sym);a.tofile(seed/f'base{b+100}_symbol{sym}.bin');manifest[str(b+100)]['tapes'][str(sym)]={'rows':len(a),'prefix_rows':len(old),'prefix_exact':True,'sha256':hashlib.sha256(a.tobytes()).hexdigest()}
 (R/'bull_bear_full_tape_manifest.json').write_text(json.dumps(manifest,indent=2));print('FULL_PREFIX_VERIFIED',[(k,sum(v['rows'] for v in z['tapes'].values())) for k,z in manifest.items()],round(time.monotonic()-tm,1),flush=True)
if __name__=='__main__':main()
