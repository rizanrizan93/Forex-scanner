"""One-factor native diagnostic, same canonical data and CP17B seed.
Copy this launcher into the verified local replay root before execution.
Not prospective certification.
"""
import argparse,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
P=Path(__file__).resolve().parent; C=P/'cp92_cp17b_control_B1'; D=P/'november_research/data/corrected'
p=argparse.ArgumentParser();p.add_argument('arm',choices=['seed-gate-only','handoff5000','handoff10000','handoff25000','handoff50000','shadowgate','earlyrisk10k','v4-control']);p.add_argument('--year',type=int,choices=[2018,2026],default=2018);p.add_argument('--cost',type=int,choices=[1,2],default=1);a=p.parse_args()
base=json.loads((C/'run.json').read_text());out=P/f'cp94_{a.arm}_{a.year}_B{a.cost}';out.mkdir();shutil.copytree(C/'seed',out/'seed');profile=json.loads((C/'profile.json').read_text());profile[0]['EndYear']=a.year
if a.arm.startswith('handoff'):profile[0]['Seed']['HandoffEquity']=int(a.arm[7:])
if a.arm=='earlyrisk10k':
 profile[0]['Seed']['HandoffEquity']=10000
 profile[0].update(EarlyRiskMask=3,EarlyRiskLook=8,EarlyRiskThreshold=.5,EarlyRiskFactor=.5,EarlyRiskLimit=50000)
if a.arm=='shadowgate':
 gate=P/'cp95_shadow_gate'; manifest=json.loads((gate/'manifest.json').read_text()); gf=gate/'gate_D1_756.txt'
 with gf.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==manifest['gate_sha256']
 assert all(x['prefix_equal'] and x['future_equity_20x_equal_before_cut'] for x in manifest['prefix_tests'].values())
 profile[0]['Seed']['HandoffGate']='D1_756'; shutil.copy2(gf,out/'seed'/gf.name)
(out/'profile.json').write_text(json.dumps(profile,indent=2)+'\n');(out/'macro_off.json').write_text('[]\n')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for k,v in base['inputs'].items():assert sha(D/k)==v
for k in ('base40057_symbol0.bin','base40057_symbol1.bin'):assert sha(C/'seed'/k)==sha(out/'seed'/k)
rt=P/('runtime' if a.arm=='seed-gate-only' else 'runtime_v4')
env={k:v for k,v in os.environ.items() if not k.startswith('RESEARCH_') and k!='BTC_SIGNAL_CACHE'};env.update({k:v for k,v in base['control_variables'].items() if not k.startswith(('RESEARCH_V5','RESEARCH_CP51','RESEARCH_CP52'))})
if a.arm=='seed-gate-only':env.update(RESEARCH_V5_FILL_GATE='1',RESEARCH_V5_SEED_SIZING='1',RESEARCH_V5_SEED_CAP='0.06')
env.update(BTC_INPUT=str(D/'BTCUSD_M1.csv'),RESEARCH_CONFIGS=str(out/'profile.json'),SEED_DATA=str(out/'seed'),MACRO_DATA=str(out/'macro_off.json'),RESEARCH_COST=str(a.cost),DOTNET_GCHeapHardLimit='0xA0000000' if a.year==2026 else '0x90000000',DOTNET_gcServer='0',DOTNET_PROCESSOR_COUNT='2')
(out/'run.json').write_text(json.dumps(dict(arm=a.arm,cost=a.cost,endyear=a.year,inputs=base['inputs'],runtime_sha256=sha(rt/'NovemberReplay.dll'),profile_sha256=sha(out/'profile.json'),classification='native offline diagnostic; full inputs, end-year truncation only; historical family pool; no production qualification',control_variables={k:v for k,v in env.items() if k.startswith('RESEARCH_')}),indent=2)+'\n')
cmd=[str(rt/'NovemberReplay'),str(D/'xau_2012_2026.csv'),str(D/'eur_2012_2026.csv'),str(out/'receipt.json'),'research','2012',str(a.year)]
with (out/'native.log').open('w') as f:r=subprocess.run(cmd,env=env,cwd=out,stdout=f,stderr=subprocess.STDOUT)
(out/'exit_code').write_text(str(r.returncode)+'\n');sys.exit(r.returncode)
