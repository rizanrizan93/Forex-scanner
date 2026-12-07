"""Independently replay CP93 shadow on physical pre-2021 inputs.
The original raw SOURCE15 catalogue and risk annotations are still historical.
"""
import os,sys,json,hashlib,subprocess,shutil
from pathlib import Path
from datetime import datetime,timezone
import struct
P=Path(__file__).resolve().parent; C=P/'cp92_cp17b_control_B1'; D=P/'november_research/data/corrected'; out=P/'cp97_shadow_physical2020_B1';out.mkdir(); inputs=out/'inputs';inputs.mkdir();seed=out/'seed';seed.mkdir()
cut=b'2021-01-01';epoch_min=int(datetime(2021,1,1,tzinfo=timezone.utc).timestamp()/60)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
meta={}
for name in ('xau_2012_2026.csv','eur_2012_2026.csv','BTCUSD_M1.csv'):
 n=0
 with (D/name).open('rb') as a,(inputs/name).open('wb') as b:
  b.write(next(a))
  for line in a:
   if line[:10]>=cut:break
   b.write(line);n+=1
 meta[name]={'rows':n,'sha256':sha(inputs/name)};print(name,n,flush=True)
# CP17B uses binary little endian records: inspect the native verified dtype first.
sys.path.insert(0,str(P/'src/research/rizan_v8_unified_20261205'))
from prepare_v9_cp17b import definitions
import numpy as np
scope,_,_=definitions();DT=scope['DT']
for sid in (0,1):
 f=f'base40057_symbol{sid}.bin'; q=np.fromfile(C/'seed'/f,DT);q=q[q['t']<epoch_min];q.tofile(seed/f);meta[f]={'rows':len(q),'sha256':sha(seed/f)}
profile=json.loads((C/'profile.json').read_text());profile[0]['EndYear']=2020;assert profile[0]['Seed']['HandoffGate']=='off';(out/'profile.json').write_text(json.dumps(profile,indent=2)+'\n');(out/'macro_off.json').write_text('[]\n')
base=json.loads((C/'run.json').read_text());env={k:v for k,v in os.environ.items() if not k.startswith('RESEARCH_') and k!='BTC_SIGNAL_CACHE'};env.update({k:v for k,v in base['control_variables'].items() if not k.startswith(('RESEARCH_V5','RESEARCH_CP51','RESEARCH_CP52'))});env.update(BTC_INPUT=str(inputs/'BTCUSD_M1.csv'),RESEARCH_CONFIGS=str(out/'profile.json'),SEED_DATA=str(seed),MACRO_DATA=str(out/'macro_off.json'),RESEARCH_COST='1',DOTNET_GCHeapHardLimit='0x70000000',DOTNET_gcServer='0',DOTNET_PROCESSOR_COUNT='1')
(out/'run.json').write_text(json.dumps({'classification':'independent CP93 shadow native physical prefix through 2020; clipped historical risk tape; no full prospective certification','inputs':meta,'runtime_sha256':sha(P/'runtime_v4/NovemberReplay.dll'),'profile_sha256':sha(out/'profile.json'),'control_variables':{k:v for k,v in env.items() if k.startswith('RESEARCH_')}},indent=2)+'\n')
cmd=[str(P/'runtime_v4/NovemberReplay'),str(inputs/'xau_2012_2026.csv'),str(inputs/'eur_2012_2026.csv'),str(out/'receipt.json'),'research','2012','2020']
with (out/'native.log').open('w') as f:r=subprocess.run(cmd,env=env,cwd=out,stdout=f,stderr=subprocess.STDOUT)
(out/'exit_code').write_text(str(r.returncode)+'\n');sys.exit(r.returncode)
