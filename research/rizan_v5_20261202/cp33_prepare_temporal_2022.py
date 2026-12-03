from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parent;D=P/'growth_temporal_2022';D.mkdir(exist_ok=False)
refs=[('xau_2012_2026.csv',b'2018-01-01','3544c84e11607fc46cb4381759c12734daf3e6d3925b4e7521f5b0f55767b5c3'),('eur_2012_2026.csv',b'2018-01-01','8ddebfc163d3159079cea94e76c9325571763703000840ef8659ecc78ba35a9e'),('BTCUSD_M1.csv',b'2019-01-01','d5de9365a896baabf27b3a7c982092d0ab8a16b1855fef530cc82ec398969141')]
a={}
for n,start,h0 in refs:
 c=0;last=b''
 with (P/'native_inputs'/n).open('rb') as f,(D/n).open('xb') as g:
  g.write(next(f))
  for l in f:
   if l[:10]<start:continue
   if l[:10]>=b'2023-01-01':break
   t=l.split(b',',1)[0];assert t>last;last=t;g.write(l);c+=1
 with (D/n).open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 assert h==h0,(n,h,h0);a[n]={'rows':c,'sha256':h,'last':last.decode()};print(n,a[n],flush=True)
p=json.loads((P/'profile/frozen_profile.json').read_bytes());p[0].update(Year=2022,EndYear=2022,Seed=None,Addon=None);b=json.dumps(p).encode();h=hashlib.sha256(b).hexdigest();assert h=='6e73c583ce4f9470f76dc9a17584a23f6239a2674a7d4e1e8b6c60b756e2ea46',h;(D/'profile.json').write_bytes(b);a['profile']={'sha256':h};(D/'input_audit.json').write_text(json.dumps(a,indent=2)+'\n');print('PASS exact 2022 inputs')
