"""CP115 isolated in-sample module ablation; no prospective certification.
Usage: python run_cp115.py ROOT OUTPUT --year 2026 --cost 1 --timeout 1800
ROOT contains frozen/, runtime_v4/, november_research/data/corrected/.
"""
import argparse, hashlib, json, os, pathlib, shutil, subprocess
p=argparse.ArgumentParser();p.add_argument('root',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('--year',type=int,default=2026,choices=range(2019,2027));p.add_argument('--cost',type=int,choices=(1,2),default=1);p.add_argument('--timeout',type=int,default=1800);a=p.parse_args()
root=a.root.resolve();out=(a.output/f'no-compression-{a.year}-B{a.cost}').resolve();out.mkdir(parents=True,exist_ok=False)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
base=root/'frozen';rt=root/'runtime_v4';D=root/'november_research/data/corrected';ref=json.loads((base/'control_reference_B2.json').read_text());freeze=json.loads((base/'FREEZE_MANIFEST.json').read_text());assert sha(rt/'NovemberReplay.dll')==ref['runtime_sha256'];assert sha(base/'profile.json')==ref['profile_sha256'];assert sha(base/'macro_off.json')==freeze['files']['macro_off.json'];assert all(sha(base/'seed'/n)==h for n,h in ref['seed_hashes'].items())
inputs=out/'inputs';inputs.mkdir();meta={};cut=f'{a.year+1}-01-01'.encode()
for n,v in ref['inputs'].items():
 src=D/n;assert sha(src)==v['sha256'];dst=inputs/n;rows=0
 if a.year==2026:dst.symlink_to(src);rows=v['rows']
 else:
  with src.open('rb') as f,dst.open('wb') as g:
   g.write(next(f))
   for line in f:
    if line[:10]>=cut:break
    g.write(line);rows+=1
 meta[n]={'rows':rows,'sha256':sha(dst),'source_sha256':v['sha256']};print(n,rows,flush=True)
shutil.copytree(base/'seed',out/'seed');shutil.copy2(base/'macro_off.json',out/'macro_off.json');cfg=json.loads((base/'profile.json').read_text());cfg[0]['EndYear']=a.year
(out/'profile.json').write_text(json.dumps(cfg,indent=2)+'\n')
env={k:v for k,v in os.environ.items() if not k.startswith('RESEARCH_') and k!='BTC_SIGNAL_CACHE'};env.update(ref['control_variables']);env.update(RESEARCH_CONFIGS=str(out/'profile.json'),SEED_DATA=str(out/'seed'),MACRO_DATA=str(out/'macro_off.json'),BTC_INPUT=str(inputs/'BTCUSD_M1.csv'),RESEARCH_COST=str(a.cost),RESEARCH_BTC_H4_COMPRESS32='0',DOTNET_GCHeapHardLimit='0xA0000000' if a.year==2026 else '0x70000000',DOTNET_gcServer='0',DOTNET_PROCESSOR_COUNT='2')
manifest={'classification':'in-sample profit-first ablation of historically loss-making BTC compression; not prospective proof','changed_rule':'RESEARCH_BTC_H4_COMPRESS32=0; retain original V4 engine and CP103 bootstrap, CP99 gate, other flags and risk','cost':a.cost,'year':a.year,'inputs':meta,'runtime_sha256':sha(rt/'NovemberReplay.dll'),'profile_sha256':sha(out/'profile.json'),'seed_hashes':ref['seed_hashes'],'control_variables':{k:v for k,v in env.items() if k.startswith('RESEARCH_')}}
(out/'run.json').write_text(json.dumps(manifest,indent=2)+'\n');cmd=[str(rt/'NovemberReplay'),str(inputs/'xau_2012_2026.csv'),str(inputs/'eur_2012_2026.csv'),str(out/'receipt.json'),'research','2012',str(a.year)]
with (out/'native.log').open('w') as f:
 try:r=subprocess.run(cmd,env=env,cwd=out,stdout=f,stderr=subprocess.STDOUT,timeout=a.timeout);code=r.returncode
 except subprocess.TimeoutExpired:code=124
(out/'exit_code').write_text(str(code)+'\n');print('PROCESS EXIT',code,flush=True)
