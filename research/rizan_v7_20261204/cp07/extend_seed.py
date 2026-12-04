"""Extend the original seven existing CP05 extra formulas beyond 2018.
No post-2018 labels used for family selection. Legacy base8400 remains retrospective.
All shadow outcomes mature strictly before any admission. Actual size via native authority.
"""
import sys,json,gzip,hashlib,copy,time
from pathlib import Path
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent; Q=P.parent/'v7cp05'; C=P.parent/'v7cp06'
sys.path[:0]=[str(C),str(Q)];import cp05_affordability_proxy as old;from allocate import allocate
end=int(pd.Timestamp('2026-11-13 03:00',tz='UTC').value//60_000_000_000);mid=old.end
H=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def load(sid):
 f=Q/'canonical'/f'{["eur","xau"][sid]}_2012_2026.csv'; cols=['timestamp','open','high','low','close']+(['spread'] if sid else []);chunks=[]
 for d in pd.read_csv(f,usecols=cols,chunksize=250000):
  d.index=pd.to_datetime(d.pop('timestamp'),utc=True);chunks.append(d)
 return pd.concat(chunks,copy=False)

def build(ds,stop,include_base=True):
 raw=[];mods={m['Id']:m for m in json.loads((old.S/'native_runs/asia_refine_b1/profiles.json').read_text())[0]['Seed']['Modules'] if m['Id'] in old.L['base_modules']};mods.update({k:dict(Id=k,Sl=2,Tp=5,Hold=4,Risk=2) for k in range(10,17)})
 for sid,d in enumerate(ds):
  q=np.frombuffer(gzip.decompress((old.S/f'native_seed/base8400_symbol{sid}.bin.gz').read_bytes()),old.DT);q=q[np.isin(q['trend']>>8,old.L['base_modules'])];assert old.sha(q.tobytes())==old.L['base'][str(sid)]['sha256'];parts=[q[q['t']<stop]] if include_base else []
  op=old.sg.generate(d,sid,stop);cr=old.sg.gen(d,ds[1-sid],sid,stop)
  for k,v in old.L['extra'].items():
   if v['symbol']!=sid:continue
   b=(op if v['kind']=='open' else cr)[tuple(v['key'])];r=np.zeros(len(b),old.DT);r['t']=b[:,0];r['symbol']=sid;r['side']=b[:,2];r['trend']=1+(int(k)<<8);r['atr']=b[:,3];r['anchor']=b[:,4];prior=r[r['t']<mid]
   assert len(prior)==v['rows'] and old.sha(prior.tobytes())==v['sha256'],(k,len(prior),old.sha(prior.tobytes()));parts.append(r)
  q=np.concatenate(parts);q=q[np.lexsort((q['trend'],q['t']))];t=d.index.asi8//60000000000;ix=np.searchsorted(t,q['t']);assert np.all(t[ix]==q['t']);mm=[mods[int(r['trend']>>8)] for r in q]
  rr=old.evaluate(t,d.open.to_numpy(),d.high.to_numpy(),d.low.to_numpy(),d.spread.to_numpy() if sid else np.full(len(d),.00001),ix,q['side'],q['atr'],q['anchor'],np.array([m['Sl'] for m in mm]),np.array([old.TP[m['Tp']] for m in mm]),np.array([old.HOLD[m['Hold']] for m in mm]),np.array([old.RISK[m['Risk']] for m in mm]),sid)
  raw.extend((r.copy(),x.copy()) for r,x in zip(q,rr));print('RAW',sid,len(q),'post2018',int((q['t']>=mid).sum()),flush=True)
 raw.sort(key=lambda x:(int(x[0]['t']),int(x[0]['symbol']),int(x[0]['trend'])));return raw,mods

def main():
 ds=[load(0),load(1)];raw,mods=build(ds,end);rows,stats=allocate(raw,mods,'FAMILY_RISK');seed=P/'seed';seed.mkdir(exist_ok=True);audit={}
 for sid in (0,1):
  z=rows[rows['symbol']==sid];prior=z[z['t']<mid];f=C/'fullseed'/f'base40901_symbol{sid}.bin';assert prior.tobytes()==f.read_bytes(),(sid,len(prior),f.stat().st_size//40)
  out=seed/f'base41001_symbol{sid}.bin';z.tofile(out);audit[str(sid)]={'prefix_exact':True,'prefix_rows':len(prior),'extension_rows':len(z)-len(prior),'sha256':H(out)}
 p=json.load(open(C/'integrated_profile.json'))[0];p['Id']='CP07_IDLE_FALLBACK';p['Seed'].update(Base=41001,HandoffGate='off',HandoffEquity=2500,GuardStart=.25,GuardFactor=.5);(P/'fallback_profile.json').write_text(json.dumps([p],indent=2)+'\n');(P/'extension_audit.json').write_text(json.dumps({'raw':len(raw),'shadow_evaluations':len(raw)*6,'stats':stats,'tapes':audit,'classification':'seven existing historically selected extra formulas extended with matured evidence; no new historical selection; partial prospective, no BTC seed data before 2019'},indent=2)+'\n');print('DONE',stats,audit,flush=True)
if __name__=='__main__':main()
