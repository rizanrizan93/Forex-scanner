"""Isolated CP98 prefix ablations. No live action; retain evidence for each run."""
import argparse,os,sys,subprocess,hashlib,json,shutil
from pathlib import Path
P=Path(__file__).resolve().parent;src=P/'cp95_shadowgate_physical2020_B1';boost=P/'cp98_selective_boost_2020';rt=P/'runtime_v4';inputs=src/'inputs'
p=argparse.ArgumentParser();p.add_argument('arm',choices=['boost','control','margin45','margin40','boost-margin45']);p.add_argument('--cost',type=int,choices=[1,2],default=1);a=p.parse_args();out=P/f'cp98_{a.arm}_2020_B{a.cost}';out.mkdir()
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
base=json.loads((src/'run.json').read_text());assert sha(rt/'NovemberReplay.dll')==base['runtime_sha256']
for name,v in base['inputs'].items():assert sha(inputs/name)==v['sha256']
source=boost if a.arm.startswith('boost') else src
if source==boost:
 m=json.loads((source/'manifest.json').read_text());assert sha(source/'profile.json')==m['profile_sha256'];assert sha(source/'seed/gate_D1_756.txt')==m['gate_sha256'];assert all(sha(source/'seed'/f'base40057_symbol{sid}.bin')==m['audit'][n]['sha256'] for sid,n in enumerate(('eur','xau')))
else:
 assert sha(source/'profile.json')==base['profile_sha256'];assert sha(source/'seed/gate_D1_756.txt')==base['gate_sha256'];assert all(sha(source/'seed'/f'base40057_symbol{sid}.bin')==base['seed'][n]['sha256'] for sid,n in enumerate(('eur','xau')))
shutil.copytree(source/'seed',out/'seed');shutil.copy2(source/'profile.json',out/'profile.json');(out/'macro_off.json').write_text('[]\n')
env={k:v for k,v in os.environ.items() if not k.startswith('RESEARCH_') and k!='BTC_SIGNAL_CACHE'};env.update(base['control_variables']);env.update(RESEARCH_CONFIGS=str(out/'profile.json'),SEED_DATA=str(out/'seed'),MACRO_DATA=str(out/'macro_off.json'),BTC_INPUT=str(inputs/'BTCUSD_M1.csv'),RESEARCH_COST=str(a.cost),DOTNET_GCHeapHardLimit='0x50000000',DOTNET_gcServer='0',DOTNET_PROCESSOR_COUNT='1')
if 'margin45' in a.arm:env['RESEARCH_ENTRY_MARGIN']='0.45'
if 'margin40' in a.arm:env['RESEARCH_ENTRY_MARGIN']='0.40'
(out/'run.json').write_text(json.dumps({'classification':'isolated native physical prefix diagnostic; historical family prior; no prospective certification','arm':a.arm,'cost':a.cost,'inputs':base['inputs'],'profile_sha256':sha(out/'profile.json'),'runtime_sha256':sha(rt/'NovemberReplay.dll'),'control_variables':{k:v for k,v in env.items() if k.startswith('RESEARCH_')}},indent=2)+'\n')
cmd=[str(rt/'NovemberReplay'),str(inputs/'xau_2012_2026.csv'),str(inputs/'eur_2012_2026.csv'),str(out/'receipt.json'),'research','2012','2020']
with (out/'native.log').open('w') as f:r=subprocess.run(cmd,env=env,cwd=out,stdout=f,stderr=subprocess.STDOUT)
(out/'exit_code').write_text(str(r.returncode)+'\n');sys.exit(r.returncode)
