"""CP44 source regeneration and legacy unmask diagnostic. No admission vectors used."""
import argparse,gzip,hashlib,json,sys,shutil
from pathlib import Path
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent; S=P/'source'; sys.path.insert(0,str(S/'freeze10512'))
from signal_generators import generate,gen
CP41=Path('/mnt/data/cp41_work/cp41_runs');D=Path('/mnt/data/cp41_work/RIZAN_NOVEMBER_REPLAY_AND_ENTRY_AUDIT_20261113/november_research/data/corrected')
L=json.loads((S/'freeze10512/FREEZE_LOCK.json').read_text()); DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]); sha=lambda b:hashlib.sha256(b).hexdigest()
baseprofile=json.loads((S/'native_runs/asia_refine_b1/profiles.json').read_text())[0]['Seed']; baseids=L['base_modules']; cutoff2019=int(pd.Timestamp('2019-01-01',tz='UTC').value//60_000_000_000)

def main():
 a=argparse.ArgumentParser(); a.add_argument('--prefix',action='store_true');args=a.parse_args(); root=P/('prefix' if args.prefix else 'full');root.mkdir(exist_ok=True); cut=pd.Timestamp('2020-01-01T00:00:00Z' if args.prefix else '2026-11-13T03:00:00Z'); end=int(cut.value//60_000_000_000); ds=[]; aud={}
 for name in ('eur','xau'):
  fn=f'{name}_2012_2026.csv';cols=['timestamp','open','high','low','close'];
  d=pd.read_csv(CP41/'prefix2019'/fn,usecols=cols) if args.prefix else pd.read_pickle(D/(fn+'.pkl'))[cols]; d['timestamp']=pd.to_datetime(d.timestamp,utc=True,format='mixed');d=d[d.timestamp<cut].set_index('timestamp');assert d.index.is_monotonic_increasing and d.index.is_unique;ds.append(d)
 for arm,base in [('LEGACY_UNMASK',40046),('SOURCE_ONLY',40047)]:
  p=root/arm/'profile';(p/'seed').mkdir(parents=True,exist_ok=True);cfg=json.loads((CP41/'profile/frozen_profile.json').read_text());cfg[0]['Seed']['Base']=base;cfg[0]['Seed']['Modules']=([m for m in baseprofile['Modules'] if m['Id'] in baseids] if arm=='LEGACY_UNMASK' else [])+[dict(Id=k,Sl=2,Tp=5,Hold=4,Risk=2) for k in range(10,17)];(p/'frozen_profile.json').write_text(json.dumps(cfg,indent=2)+'\n'); shutil.copy2(CP41/('prefix2019/profile/seed' if args.prefix else 'profile/seed')/'gate_D1_756.txt',p/'seed/gate_D1_756.txt')
 for sid in (0,1):
  old=np.frombuffer(gzip.decompress((S/f'native_seed/base8400_symbol{sid}.bin.gz').read_bytes()),DT);old=old[np.isin(old['trend']>>8,baseids)];assert sha(old.tobytes())==L['base'][str(sid)]['sha256']; op=generate(ds[sid],sid,end);cr=gen(ds[sid],ds[1-sid],sid,end);parts=[]; aud[str(sid)]={'base_rows':len(old),'family':{}}
  for mod,desc in L['extra'].items():
   if desc['symbol']!=sid:continue
   x=(op if desc['kind']=='open' else cr)[tuple(desc['key'])]; q=np.zeros(len(x),DT);q['t']=x[:,0];q['symbol']=sid;q['side']=x[:,2];q['trend']=1+(int(mod)<<8);q['atr']=x[:,3];q['anchor']=x[:,4]; early=q[q['t']<cutoff2019]; actual=sha(early.tobytes()); assert actual==desc['sha256'],(mod,len(early),actual,desc['sha256']); parts.append(q);aud[str(sid)]['family'][mod]={'rows':len(q),'early_rows':len(early),'early_sha256':actual};print('FAMILY',sid,mod,len(q),'early hash exact',flush=True)
  for arm,base in [('LEGACY_UNMASK',40046),('SOURCE_ONLY',40047)]:
   q=np.concatenate(([old] if arm=='LEGACY_UNMASK' else [])+parts);q=q[np.lexsort((q['trend'],q['t']))]; early=q[q['t']<cutoff2019];p=root/arm/'profile/seed'/f'base{base}_symbol{sid}.bin';p.write_bytes(q.tobytes());aud[str(sid)][arm]={'rows':len(q),'sha256':sha(q.tobytes()),'early_rows':len(early),'early_sha256':sha(early.tobytes())};print(arm,sid,len(q),len(early),sha(early.tobytes()),flush=True)
  del op,cr,parts
 (root/'source_audit.json').write_text(json.dumps(aud,indent=2)+'\n')
if __name__=='__main__':main()
