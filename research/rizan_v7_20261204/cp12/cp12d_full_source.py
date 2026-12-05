#!/usr/bin/env python3
"""Extend seven raw families to canonical full cutoff; archived 8400 base only pre2019.
Exact early signal and selector prefix required. Diagnostic, not independent OOS."""
from cp12a_seed import *
cut=pd.Timestamp('2026-11-13T03:00:00Z');end=int(cut.value//60_000_000_000);data=R/'november_research/data/corrected';ds=[];audit={}
for sid,name in enumerate(['eur','xau']):
 cols=['timestamp','open','high','low','close']+(['spread'] if sid else [])
 d=pd.read_csv(data/f'{name}_2012_2026.csv',usecols=cols,parse_dates=['timestamp'],date_format='ISO8601').set_index('timestamp');assert d.index.max()<cut;ds.append(d);print('FULL INPUT',sid,len(d),flush=True)
P=R/'cp12d';seed=P/'seed';seed.mkdir(parents=True,exist_ok=True)
for sid in (0,1):
 d=ds[sid]; raw=np.frombuffer(gzip.decompress((R/'legacy/native_seed'/f'base8400_symbol{sid}.bin.gz').read_bytes()),DT);old=raw[np.isin(raw['trend']>>8,L['base_modules'])];assert sha(old.tobytes())==L['base'][str(sid)]['sha256'];parts=[old.copy()];fam={}
 op=generate(d,sid,end);cr=gen(d,ds[1-sid],sid,end)
 for mod,desc in L['extra'].items():
  if desc['symbol']!=sid:continue
  x=(op if desc['kind']=='open' else cr)[tuple(desc['key'])];q=np.zeros(len(x),DT);q['t']=x[:,0];q['symbol']=sid;q['side']=x[:,2];q['trend']=1+(int(mod)<<8);q['atr']=x[:,3];q['anchor']=x[:,4];early=q[q['t']<END];assert sha(early.tobytes())==desc['sha256'],(mod,len(early),sha(early.tobytes()));parts.append(q);fam[mod]={'full':len(q),'early':len(early)}
 q=np.concatenate(parts);q=q[np.lexsort((q['trend'],q['t']))];q=q[q['t']<end];q['idx']=0
 v,a=select(q,d,sid);expected=np.fromfile(R/'cp12a/PERSIST/seed'/f'base41231_symbol{sid}.bin',DT);assert v[v['t']<END].tobytes()==expected.tobytes(),sid
 v.tofile(seed/f'base41232_symbol{sid}.bin');audit[str(sid)]={'full_families':fam,'selection':a,'early_selected_exact':True,'full_sha256':sha(v.tobytes()),'historical_base_rows':len(old)};print('FULL SOURCE',sid,audit[str(sid)],flush=True)
 del op,cr,q,v,parts
cfg=json.loads((R/'cp12a/PERSIST35/profile.json').read_text());cfg[0]['Id']='CP12D_PERSIST35_STATIC08';cfg[0]['EndYear']=2026;cfg[0]['Seed'].update(Base=41232,SeedOnly=False,HandoffEquity=2500);(P/'profile.json').write_text(json.dumps(cfg,indent=2)+'\n');shutil.copy2(R/'recovered_profile/seed/gate_D1_756.txt',seed/'gate_D1_756.txt');(P/'source_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
