"""Reproduce frozen CP117 inputs, optionally replay 2019 or extend unchanged to 2026.
Requires exact canonical market files, SOURCE15 tapes and V4 runtime.
Historical research only; no prospective or live qualification.
"""
import argparse, datetime as dt, hashlib, json, os, pathlib, subprocess, sys
import cp103_bootstrap as m
import numpy as np
import pandas as pd
P=pathlib.Path(__file__).resolve().parent
CANONICAL={'xau_2012_2026.csv':'defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7','eur_2012_2026.csv':'710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5','BTCUSD_M1.csv':'9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51'}
PREFIX={'xau_2012_2026.csv':'3b5c365f59f9f7e79cbf709eb91de078c02a2b11da4b182840d21aecbe75e13c','eur_2012_2026.csv':'b2096ed7a1b738f0827afda57663af7cd460498ed50ffc2f3e26356f5931f151','BTCUSD_M1.csv':'b8122b167ddc431d635bf15a1594072e2ac8826f1afe665528cd12758882f512'}
SOURCE=['ab539d07c2fcf38c41fffbed61850bbed838fdf99b4d3e4c62ddc234fcf19291','a238f2ffbfcf28cd534e2ee385c2decb9293fe9ffabeb1d932fb83d9ba741207']
SEEDS=['8c47760144bc982e653dc388c9a4b42ab85d6c3c788be416322f7a993cc42ab4','5ba54b6004f4202eeab3e3f3a8eb6dd95498a54d4c4eacceef7c59933180367b']
GATE='38e4476c02fc0c2b309d9b29019c8a944bf65e255592d1da27a53d7e2c007f0d'
PROFILE='c883e5af277dd5c53c028299da13d66b6384d01e789bc886517a2ed3d0027191'
RUNTIME='6d7d0d6ace66a384c2854377490bf113ccca71f711a599db876503f83e0d6f0a'
RANGES='20170419:20170426 20170430:20170506 20170603:20170610 20170614:20170717 20171010:20171017 20171023:20171031 20171109:20171205 20180701:20180724 20180726:20180731 20180802:20180802 20180804:20180808 20180811:20180816 20180821:20180825 20181228:20190103 20190228:20190702 20190709:20190715 20190913:20190922 20190927:20190930 20191004:20191009 20191016:20191202 20191206:20191211 20191214:20191217'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(p,expected):
 if sha(p)!=expected:raise ValueError(f'Hash mismatch: {p}')
def main():
 p=argparse.ArgumentParser()
 for n in ('inputs','source15','runtime','output'):p.add_argument('--'+n,type=pathlib.Path,required=True)
 p.add_argument('--year',type=int,choices=(2019,2026),default=2019);p.add_argument('--cost',type=int,choices=(1,2),default=1);p.add_argument('--prepare-only',action='store_true');p.add_argument('--timeout',type=int,default=3600);a=p.parse_args()
 I,S,R,O=(getattr(a,n).resolve() for n in ('inputs','source15','runtime','output'));check(P/'profile.json',PROFILE);check(R/'NovemberReplay.dll',RUNTIME);O.mkdir(parents=True);D=O/'inputs2019';D.mkdir();seed=O/'seed';seed.mkdir()
 for n,h in CANONICAL.items():
  check(I/n,h)
  with (I/n).open('rb') as f,(D/n).open('wb') as g:
   g.write(next(f))
   for l in f:
    if l[:10]>=b'2020-01-01':break
    g.write(l)
  check(D/n,PREFIX[n])
 cfg=json.loads((P/'profile.json').read_text());orig=m.mods.copy();bank={x['Id']:x for x in cfg[0]['Seed']['Modules']};m.mods={k:dict(v,**{z:bank[m.encode(k,0)][z] for z in ('Sl','Tp','Hold')}) for k,v in orig.items()};audit={}
 for sid,n in enumerate(('eur','xau')):
  raw=S/f'source15_symbol{sid}.bin';check(raw,SOURCE[sid]);q=np.fromfile(raw,m.DT);q=q[q['t']<int(pd.Timestamp('2020-01-01',tz='UTC').timestamp()/60)]
  d=pd.read_csv(D/f'{n}_2012_2026.csv',usecols=['timestamp','open','high','low']+(['spread'] if sid else []),parse_dates=['timestamp'],date_format='ISO8601').set_index('timestamp');assert d.index.is_monotonic_increasing and d.index.is_unique
  z,_,info=m.choose(q,d,sid);cut=pd.Timestamp('2016-01-01',tz='UTC');cm=int(cut.timestamp()/60);pre,_,_=m.choose(q[q['t']<cm],d[d.index<cut],sid);assert pre.tobytes()==z[z['t']<cm].tobytes()
  f=seed/f'base40057_symbol{sid}.bin';z.tofile(f);check(f,SEEDS[sid]);audit[n]={**info,'prefix_equal':True,'sha256':sha(f)};print(n,audit[n],flush=True)
 days=[]
 for interval in RANGES.split():
  t,end=(dt.datetime.strptime(x,'%Y%m%d').date() for x in interval.split(':'))
  while t<=end:days.append(t.strftime('%Y%m%d'));t+=dt.timedelta(days=1)
 g=seed/'gate_D1_756.txt';g.write_text('\n'.join(days)+'\n');check(g,GATE);assert len(days)==365
 cfg[0]['EndYear']=a.year;(O/'profile.json').write_text(json.dumps(cfg,indent=2)+'\n');(O/'macro_off.json').write_text('[]\n');market=D if a.year==2019 else I
 env={k:v for k,v in os.environ.items() if not k.startswith('RESEARCH_') and k!='BTC_SIGNAL_CACHE'};env.update(RESEARCH_CONFIGS=str(O/'profile.json'),RESEARCH_PATH='B',RESEARCH_COST=str(a.cost),RESEARCH_BTC_H4_COMPRESS32='1',RESEARCH_XAU_H2_COMPRESS32='1',RESEARCH_XAU_H4_SWEEP16='1',RESEARCH_XAU_H4_TREND24='1',RESEARCH_SHADOW_ROUTER='1',RESEARCH_V3_SHADOW_AUDIT='0',RESEARCH_ENTRY_MARGIN='0.40',SEED_DATA=str(seed),MACRO_DATA=str(O/'macro_off.json'),BTC_INPUT=str(market/'BTCUSD_M1.csv'),DOTNET_GCHeapHardLimit='0x70000000' if a.year==2019 else '0xA0000000',DOTNET_gcServer='0',DOTNET_PROCESSOR_COUNT='1' if a.year==2019 else '2')
 cmd=[str(R/'NovemberReplay'),str(market/'xau_2012_2026.csv'),str(market/'eur_2012_2026.csv'),str(O/'receipt.json'),'research','2012',str(a.year)]
 (O/'run.json').write_text(json.dumps({'classification':'frozen CP117 historical replay; 2019 frozen seed/gate unchanged for 2026 extension, not independent prospective','audit':audit,'seed_hashes':{f.name:sha(f) for f in seed.iterdir()},'input_hashes':PREFIX if a.year==2019 else CANONICAL,'profile_sha256':sha(O/'profile.json'),'runtime_sha256':RUNTIME,'cost':a.cost,'year':a.year,'controls':{k:v for k,v in env.items() if k.startswith('RESEARCH_')},'command':cmd},indent=2)+'\n');print('PREPARED: both seed hashes, gate and physical prefix inputs exact',flush=True)
 if a.prepare_only:return
 with (O/'native.log').open('w') as f:
  try:code=subprocess.run(cmd,env=env,cwd=O,stdout=f,stderr=subprocess.STDOUT,timeout=a.timeout).returncode
  except subprocess.TimeoutExpired:code=124
 (O/'exit_code').write_text(str(code)+'\n');print('EXIT',code,flush=True);sys.exit(code)
if __name__=='__main__':main()
