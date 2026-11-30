"""Recover the frozen Phase-A historical candidate without previous research ZIPs.

Python 3.11/3.12, numpy==2.3.5, pandas==2.2.3.
Usage: python restore_10512.py --inputs <directory> --output <directory>
       python restore_10512.py --verify-static
Historical admission vectors are frozen decisions, NOT a live adaptive policy.
"""
import argparse,base64,gzip,hashlib,json,re,struct,zlib
from pathlib import Path
D=Path(__file__).resolve().parent
ROOT=D.parents[1]
L=json.loads((D/'FREEZE_LOCK.json').read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()

def require(condition,message):
 if not condition:raise ValueError(message)

def codes(d):
 c=zlib.decompress(base64.b64decode(d['codes'],validate=True))
 require(len(c)==d['rows'] and all(k in (0,1,2,3,4) for k in c) and sum(k!=0 for k in c)==d['selected'],'ADMISSION_CODES_INVALID')
 return c

def verify_static():
 profile=(D/'profiles.json').read_bytes()
 require(sha(profile)==L['profile_sha256'],'PROFILE_HASH')
 transfer=(ROOT/L['base_transfer']).read_bytes()
 git_blob=hashlib.sha1(('blob '+str(len(transfer))+'\0').encode()+transfer).hexdigest()
 require(git_blob==L['base_transfer_git_blob'],'BASE_TRANSFER_GIT_BLOB')
 records={}
 for m in re.finditer(r'^FILE (\S+) ([a-f0-9]{64})\n([\s\S]*?)\nEND$',transfer.decode(),re.M):
  raw=base64.b64decode(m[3]);require(sha(raw)==m[2],m[1]);records[m[1]]=raw
 bases={}
 for s in range(2):
  raw=gzip.decompress(records[f'native_seed/base8400_symbol{s}.bin.gz'])
  require(len(raw)%40==0,'RECORD_SIZE')
  b=b''.join(raw[i:i+40] for i in range(0,len(raw),40) if struct.unpack_from('<i',raw,i+20)[0]>>8 in L['base_modules'])
  d=L['base'][str(s)]
  require(len(b)==40*d['rows'] and sha(b)==d['sha256'],'BASE_TAPE_HASH')
  codes(d);bases[s]=b
 for d in L['extra'].values():codes(d)
 print('STATIC_VERIFIED: exact profile, parent tape and nine admission code vectors',flush=True)
 return profile,bases

def restore(inputs,out):
 import numpy as np,pandas as pd
 from signal_generators import generate,gen,END
 profile,bases=verify_static()
 require(np.__version__==L['environment']['numpy'] and pd.__version__==L['environment']['pandas'],'DEPENDENCY_VERSION')
 for name,d in L['inputs'].items():
  with (inputs/name).open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
  require(actual==d['sha256'],'INPUT_HASH '+name)
 ds=[]
 for name in ['eur','xau']:
  d=pd.read_csv(inputs/f'{name}_2012_2026.csv',usecols=['timestamp','open','high','low','close'])
  d.index=pd.to_datetime(d.pop('timestamp'),utc=True,format='mixed');ds.append(d)
 DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')])
 out.mkdir(parents=True,exist_ok=True);(out/'native_seed').mkdir(exist_ok=True)
 valid_ids={m['Id'] for m in json.loads(profile)[0]['Seed']['Modules']}
 def apply(q,d):
  c=np.frombuffer(codes(d),np.uint8);require(len(q)==len(c) and sha(q.tobytes())==d['sha256'],'RAW_SIGNAL_HASH')
  keep=c!=0;r=q[keep].copy();old=r['trend'].copy()
  r['idx']=0;r['trend']=(old&255)+((((old>>8)-1)*4+c[keep].astype(np.int32))<<8)
  require(set(r['trend']>>8)<=valid_ids,'MODULE_REGISTRY')
  return r
 for s in range(2):
  old=np.frombuffer(bases[s],DT)
  parts=[apply(old,L['base'][str(s)])]
  op=generate(ds[s],s,END);cr=gen(ds[s],ds[1-s],s,END)
  for mod,d in L['extra'].items():
   if d['symbol']!=s:continue
   b=(op if d['kind']=='open' else cr)[tuple(d['key'])]
   q=np.zeros(len(b),DT);q['t']=b[:,0];q['symbol']=s;q['side']=b[:,2];q['trend']=1+(int(mod)<<8);q['atr']=b[:,3];q['anchor']=b[:,4]
   parts.append(apply(q,d));print('MODULE_VERIFIED',mod,len(q),d['selected'],flush=True)
  q=np.concatenate(parts);q=q[np.lexsort((q['trend'],q['t']))];raw=q.tobytes();expected=L['tapes'][str(s)]
  require(len(q)==expected['rows'] and sha(raw)==expected['sha256'],'FINAL_TAPE_HASH')
  (out/'native_seed'/f'base10512_symbol{s}.bin').write_bytes(raw)
  print('EXACT_TAPE',s,len(q),sha(raw),flush=True)
 (out/'profiles.json').write_bytes(profile)
 print('10512_EXACT_RESTORE_PASS',L['profile_sha256'],flush=True)

if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--inputs',type=Path);a.add_argument('--output',type=Path);a.add_argument('--verify-static',action='store_true');p=a.parse_args()
 if p.verify_static:verify_static()
 else:
  require(p.inputs is not None and p.output is not None,'INPUT_OUTPUT_REQUIRED');restore(p.inputs,p.output)
