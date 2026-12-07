"""Physical market prefix native diagnostic. Historical SOURCE15 universe remains a limitation."""
import sys,os,subprocess,shutil,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent; sys.path.insert(0,str(P/'src/research/rizan_v8_unified_20261205'))
from prepare_v9_cp17b import definitions
from run_replay import CANONICAL,SIGNALS,verify
D=P/'november_research/data/corrected'; G=P/'cp95_shadow_gate'; C=P/'cp92_cp17b_control_B1';out=P/'cp95_shadowgate_physical2020_B1';out.mkdir();inputs=out/'inputs';inputs.mkdir();seed=out/'seed';seed.mkdir()
cut=pd.Timestamp('2021-01-01T00:00:00Z'); minute=cut.value//60_000_000_000
verify(D,CANONICAL);verify(P/'source15',SIGNALS)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
meta={}
for name in CANONICAL:
 n=0
 with (D/name).open('rb') as a,(inputs/name).open('wb') as b:
  b.write(next(a))
  for line in a:
   if line[:10]>=b'2021-01-01':break
   b.write(line);n+=1
 meta[name]={'rows':n,'sha256':sha(inputs/name)};print(name,n,flush=True)
scope,_,_=definitions();audit={}
for sid,name in enumerate(('eur','xau')):
 cols=['timestamp','open','high','low']+(['spread'] if sid else [])
 file=inputs/f'{name}_2012_2026.csv'; d=pd.read_csv(file,usecols=cols,parse_dates=['timestamp'],date_format='ISO8601').set_index('timestamp')
 assert d.index.is_monotonic_increasing and d.index.is_unique and d.index.max()<cut
 q=np.fromfile(P/'source15'/f'source15_symbol{sid}.bin',dtype=scope['DT']); q=q[q['t']<minute]; z,info=scope['choose'](q,d,sid)
 original=np.fromfile(P/'cp92_cp17b_tape'/f'source15_symbol{sid}.bin',dtype=scope['DT']); original=original[original['t']<minute]; assert original.tobytes()==z.tobytes(),sid
 f=seed/f'base40057_symbol{sid}.bin'; z.tofile(f);audit[name]={'rows':len(z),'exact_regenerated_risk_prefix':True,'sha256':sha(f)};print(name,len(z),'annotation exact',flush=True);del d,q,z,original
m=json.loads((G/'manifest.json').read_text()); assert sha(G/'gate_D1_756.txt')==m['gate_sha256']; days=[x for x in (G/'gate_D1_756.txt').read_text().splitlines() if int(x)<20210101]; assert len(days)==m['prefix_tests']['2021']['prefix_days'];(seed/'gate_D1_756.txt').write_text(''.join(x+'\n' for x in days))
profile=json.loads((C/'profile.json').read_text());profile[0]['EndYear']=2020;profile[0]['Seed']['HandoffGate']='D1_756';(out/'profile.json').write_text(json.dumps(profile,indent=2)+'\n');(out/'macro_off.json').write_text('[]\n')
base=json.loads((C/'run.json').read_text());env={k:v for k,v in os.environ.items() if not k.startswith('RESEARCH_') and k!='BTC_SIGNAL_CACHE'};env.update({k:v for k,v in base['control_variables'].items() if not k.startswith(('RESEARCH_V5','RESEARCH_CP51','RESEARCH_CP52'))});env.update(BTC_INPUT=str(inputs/'BTCUSD_M1.csv'),RESEARCH_CONFIGS=str(out/'profile.json'),SEED_DATA=str(seed),MACRO_DATA=str(out/'macro_off.json'),RESEARCH_COST='1',DOTNET_GCHeapHardLimit='0x70000000',DOTNET_gcServer='0',DOTNET_PROCESSOR_COUNT='1')
(out/'run.json').write_text(json.dumps({'classification':'native physical market prefix 2012–2020; original raw family tape clipped, risk annotations independently regenerated; shadow evidence donor historically selected; no prospective certification','cutoff':cut.isoformat(),'inputs':meta,'seed':audit,'gate_sha256':sha(seed/'gate_D1_756.txt'),'gate_days':len(days),'runtime_sha256':sha(P/'runtime_v4/NovemberReplay.dll'),'profile_sha256':sha(out/'profile.json'),'control_variables':{k:v for k,v in env.items() if k.startswith('RESEARCH_')}},indent=2)+'\n')
cmd=[str(P/'runtime_v4/NovemberReplay'),str(inputs/'xau_2012_2026.csv'),str(inputs/'eur_2012_2026.csv'),str(out/'receipt.json'),'research','2012','2020']
with (out/'native.log').open('w') as f:r=subprocess.run(cmd,env=env,cwd=out,stdout=f,stderr=subprocess.STDOUT)
(out/'exit_code').write_text(str(r.returncode)+'\n');sys.exit(r.returncode)
