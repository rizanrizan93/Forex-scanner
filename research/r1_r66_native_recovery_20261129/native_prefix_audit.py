"""Independent price-prefix reconstruction and actual native ledger comparison.
Compare transactions completed before 2020-12-01, away from terminal cutoff.
Rebuild native signal caches with physically truncated price files, not full caches.
"""
from pathlib import Path
import json,hashlib,gzip,sys
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent;P=ROOT/'native_runs'/'prefix2020';P.mkdir(exist_ok=True);DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);CUT=pd.Timestamp('2021-01-01',tz='UTC');COMPARISON='2020-12-01T00:00:00Z'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def prepare():
 o=P/'inputs';o.mkdir(exist_ok=True);s=P/'seed';s.mkdir(exist_ok=True);manifest={}
 for name in ['xau_2012_2026.csv','eur_2012_2026.csv','BTCUSD_M1.csv']:
  src=ROOT/'native_inputs'/name;dst=o/name;n=0
  with src.open('rb') as f,dst.open('wb') as g:
   g.write(f.readline())
   for line in f:
    if line[:4]>=b'2021':break
    g.write(line);n+=1
  manifest[name]={'source_sha256':sha(src),'prefix_sha256':sha(dst),'rows':n,'future_rows_removed':True}
 p=ROOT/'native_seed'/'base31_symbol0.bin';a=np.fromfile(p,dtype=DT);b=a[a['t']<CUT.value//60_000_000_000];b.tofile(s/p.name);manifest[p.name]={'source_sha256':sha(p),'prefix_sha256':sha(s/p.name),'rows':len(b),'future_rows_removed':True};q=json.loads((ROOT/'native_runs/core2012/b2/profiles.json').read_text())[0];q.update(Id='NATIVE_PREFIX2020_R8',EndYear=2020);(P/'profiles.json').write_text(json.dumps([q],indent=2));(P/'input_manifest.json').write_text(json.dumps(manifest,indent=2));print('PREFIX_INPUTS',manifest,flush=True)
def verify():
 f=ROOT/'native_runs/core2012/b1/NATIVE_FULL_CORE2012_R8_B_cost1.json.gz';p=P/'isolated'/'NATIVE_PREFIX2020_R8_B_cost1.json.gz';full=json.load(gzip.open(f,'rt'));prefix=json.load(gzip.open(p,'rt'));fields=['Entry','Exit','Symbol','Pnl','Children','AcceptedChildren','Origin'];select=lambda a:[{k:r[k] for k in fields} for r in a['Ledger'] if r['Exit']<COMPARISON];a,b=select(full),select(prefix);passed=a==b;detail={'classification':'ACTUAL_NATIVE_PREFIX_LEDGER_TEST','comparison_exclusive':COMPARISON,'full_receipt_sha256':sha(f),'prefix_receipt_sha256':sha(p),'full_completed_baskets':len(a),'prefix_completed_baskets':len(b),'exact_match':passed,'full_summary_cutoff':full['Summary']['ActualCutoff'],'prefix_summary_cutoff':prefix['Summary']['ActualCutoff'],'note':'Physically truncated price and seed files; regenerated XAU/EUR/BTC caches; comparison excludes final month. No certification of historical macro vintage, independent OOS, or all strategy paths.'}
 if not passed:
  detail['first_difference']=next(({'index':i,'full':x,'prefix':y} for i,(x,y) in enumerate(zip(a,b)) if x!=y),None)
 (ROOT/'native_prefix_audit_result.json').write_text(json.dumps(detail,indent=2));print('PREFIX_VERIFY',detail,flush=True)
if __name__=='__main__':prepare() if sys.argv[1]=='prepare' else verify()
