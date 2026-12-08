import pathlib,hashlib,os,json,shutil,subprocess,sys
P=pathlib.Path(__file__).resolve().parent
D=P/'november_research/data/corrected';rt=P/'runtime_v4';base=P/'prior/cp105_2021_B1'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
expected={'xau_2012_2026.csv':'defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7','eur_2012_2026.csv':'710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5','BTCUSD_M1.csv':'9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51'}
controls=json.loads((base/'run.json').read_text());assert sha(rt/'NovemberReplay.dll')==controls['runtime_sha256'];assert sha(base/'profile.json')==controls['profile_sha256'];meta={}
for name,h in expected.items():
 assert sha(D/name)==h
 pre=hashlib.sha256();n0=n=0;last=None
 with (D/name).open('rb') as f:
  pre.update(next(f))
  for line in f:
   n+=1;last=line[:25].decode()
   if line[:10]<b'2022-01-01':pre.update(line);n0+=1
 assert pre.hexdigest()==controls['inputs'][name]['hash'] and n0==controls['inputs'][name]['rows']
 meta[name]={'rows':n,'sha256':h,'prefix_2021_exact':True,'new_rows':n-n0,'last':last};print(name,meta[name],flush=True)
cost=int(sys.argv[1]) if len(sys.argv)>1 else 1
out=P/f'cp106_2026_B{cost}';out.mkdir();shutil.copytree(base/'seed',out/'seed')
assert {p.name:sha(p) for p in (out/'seed').iterdir()}==controls['seed_hashes']
cfg=json.loads((base/'profile.json').read_text());cfg[0]['EndYear']=2026;(out/'profile.json').write_text(json.dumps(cfg,indent=2)+'\n');shutil.copy2(base/'macro_off.json',out/'macro_off.json')
env={k:v for k,v in os.environ.items() if not k.startswith('RESEARCH_') and k!='BTC_SIGNAL_CACHE'};env.update(controls['control_variables']);env.update(RESEARCH_CONFIGS=str(out/'profile.json'),SEED_DATA=str(out/'seed'),MACRO_DATA=str(out/'macro_off.json'),BTC_INPUT=str(D/'BTCUSD_M1.csv'),RESEARCH_COST=str(cost),DOTNET_GCHeapHardLimit='0xA0000000',DOTNET_gcServer='0',DOTNET_PROCESSOR_COUNT='2')
(out/'run.json').write_text(json.dumps(dict(classification='Frozen CP105 historical extension, not independently prospective. Only EndYear and input range extended.',initial=100,inputs=meta,cost=cost,profile_sha256=sha(out/'profile.json'),runtime_sha256=sha(rt/'NovemberReplay.dll'),seed_hashes=controls['seed_hashes'],control_variables={k:v for k,v in env.items() if k.startswith('RESEARCH_')}),indent=2)+'\n')
cmd=[str(rt/'NovemberReplay'),str(D/'xau_2012_2026.csv'),str(D/'eur_2012_2026.csv'),str(out/'receipt.json'),'research','2012','2026']
with (out/'native.log').open('w') as f:r=subprocess.run(cmd,env=env,cwd=out,stdout=f,stderr=subprocess.STDOUT)
(out/'exit_code').write_text(str(r.returncode)+'\n');print('TERMINAL PROCESS',cost,r.returncode,flush=True)
