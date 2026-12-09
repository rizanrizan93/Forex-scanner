"""Fail-closed CP136A reproduction. Raw market inputs and archived runtime are separate.
Extract the evidence zip to --evidence and the runtime zip to --runtime.
No strategy change, no download, no LIVE connection. Fresh output directory mandatory."""
import argparse, hashlib, json, os, pathlib, subprocess, sys
P=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(p,h):
 if not p.is_file() or sha(p)!=h:raise RuntimeError(f'MISSING_OR_HASH_MISMATCH {p}')
def main():
 a=argparse.ArgumentParser()
 for k in ['inputs','runtime','evidence','output']:a.add_argument('--'+k,type=pathlib.Path,required=True)
 a.add_argument('--cost',type=int,choices=[1,2],default=1)
 a.add_argument('--verify-only',action='store_true')
 q=a.parse_args();I,R,E,O=[getattr(q,k).resolve() for k in ['inputs','runtime','evidence','output']]
 lock=json.loads((P/'FREEZE_LOCK.json').read_text());h=lock['sha256']
 seed=E/'cp136/cp117/seed';market=E/'cp136/market'
 checks={I/'xau_2012_2026.csv':h['corrected_xau'],I/'eur_2012_2026.csv':h['corrected_eur'],I/'BTCUSD_M1.csv':h['btc'],R/'NovemberReplay.dll':h['runtime'],P/'profile.json':h['profile'],seed/'base40057_symbol0.bin':h['seed_eur'],seed/'base40057_symbol1.bin':h['seed_xau'],market/'market_daily.csv':h['daily']}
 for f,v in checks.items():check(f,v)
 # Verify every runtime archive manifest member, not merely the DLL.
 for line in (R/'SHA256SUMS').read_text().splitlines():
  digest,name=line.split(maxsplit=1);f=(R/name.lstrip('*')).resolve()
  if not f.is_relative_to(R):raise RuntimeError('RUNTIME_MANIFEST_PATH')
  check(f,digest)
 print('CP136A PINNED INPUTS VERIFIED',flush=True)
 if q.verify_only:return
 O.mkdir(parents=True,exist_ok=False);B=O/'B1' if q.cost==1 else O/'B2';B.mkdir()
 macro=O/'macro_off.json';macro.write_text('[]\n')
 env={k:v for k,v in os.environ.items() if not k.startswith('RESEARCH_') and k not in ['BTC_SIGNAL_CACHE','BTC_SEVEN_DAY','BTC_INPUT','SEED_DATA','MACRO_DATA']}
 env.update(RESEARCH_CONFIGS=str(P/'profile.json'),RESEARCH_PATH='B',RESEARCH_COST=str(q.cost),SEED_DATA=str(seed),MACRO_DATA=str(macro),BTC_INPUT=str(I/'BTCUSD_M1.csv'),DOTNET_GCHeapHardLimit='0xB8000000',DOTNET_gcServer='0',DOTNET_PROCESSOR_COUNT='2',RESEARCH_XAU_H2_COMPRESS32='1',RESEARCH_XAU_H4_SWEEP16='1',RESEARCH_XAU_H4_TREND24='1',RESEARCH_BTC_H4_COMPRESS32='1',RESEARCH_SHADOW_ROUTER='1',RESEARCH_V3_SHADOW_AUDIT='0',RESEARCH_ENTRY_MARGIN='0.40',RESEARCH_CAAE_SHADOW=str(market),RESEARCH_NATIVE_BEAR='off')
 cmd=[str(R/'NovemberReplay'),str(I/'xau_2012_2026.csv'),str(I/'eur_2012_2026.csv'),str(B/'receipt.json'),'research','2012','2026']
 (B/'run_identity.json').write_text(json.dumps({'inputs':{str(f):v for f,v in checks.items()},'command':cmd,'flags':{k:v for k,v in env.items() if k.startswith('RESEARCH_')},'cost':q.cost},indent=2)+'\n')
 with (B/'native.log').open('w') as f:r=subprocess.run(cmd,cwd=B,env=env,stdout=f,stderr=subprocess.STDOUT)
 (B/'exit_code').write_text(str(r.returncode)+'\n');sys.exit(r.returncode)
if __name__=='__main__':main()
