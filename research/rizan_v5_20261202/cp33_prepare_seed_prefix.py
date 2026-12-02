#!/usr/bin/env python3
"""Prepare strictly physically truncated Seed inputs, no post-cutoff price bars.
BTC canonical feed starts 2019, hence header-only. Pinned simulator may reject
an empty BTC stream; do not substitute later bars or silently change runtime.
"""
import datetime,hashlib,json,struct
from pathlib import Path
P=Path(__file__).resolve().parent; D=P/'seed_train_2012_2018'; D.mkdir(exist_ok=False)
CUTOFF=b'2019-01-01'; T=int(datetime.datetime(2019,1,1,tzinfo=datetime.timezone.utc).timestamp()//60)
results={}
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
for name in ('xau_2012_2026.csv','eur_2012_2026.csv','BTCUSD_M1.csv'):
    src=P/'native_inputs'/name;dst=D/name;n=0;first=last=None
    with src.open('rb') as f,dst.open('xb') as g:
        g.write(next(f))
        for line in f:
            if line[:10]>=CUTOFF:break
            stamp=line.split(b',',1)[0]
            assert last is None or stamp>last
            if first is None:first=stamp
            last=stamp;g.write(line);n+=1
    assert (name=='BTCUSD_M1.csv' and n==0) or (name!='BTCUSD_M1.csv' and n>0 and last[:10]<CUTOFF)
    results[name]={'rows':n,'first':first.decode() if first else None,'last':last.decode() if last else None,'sha256':digest(dst),'source_sha256':digest(src)}
s=D/'seed';s.mkdir()
for src in sorted((P/'profile/seed').glob('base10512_symbol*.bin')):
    raw=src.read_bytes();assert len(raw)%40==0
    records=[raw[i:i+40] for i in range(0,len(raw),40)]
    rows=[r for r in records if struct.unpack_from('<q',r)[0]<T]
    assert all(struct.unpack_from('<q',r)[0]<T for r in rows)
    dst=s/src.name;dst.write_bytes(b''.join(rows));results['seed/'+src.name]={'rows':len(rows),'sha256':digest(dst),'source_sha256':digest(src)}
src=P/'profile/seed/gate_D1_756.txt';dst=s/src.name
lines=[x for x in src.read_bytes().splitlines(keepends=True) if int(x.strip())<20190101]
dst.write_bytes(b''.join(lines));results['seed/'+src.name]={'rows':len(lines),'sha256':digest(dst),'source_sha256':digest(src)}
profile=json.loads((P/'profile/frozen_profile.json').read_bytes());assert len(profile)==1
profile[0]['EndYear']=2018;dst=D/'profile.json';dst.write_text(json.dumps(profile,indent=2)+'\n');results['profile.json']={'sha256':digest(dst),'change':'EndYear only'}
assert results['BTCUSD_M1.csv']['rows']==0
out={'classification':'Physical pre-2019 input preparation only; retrospective seed tape selection not proven causal. BTC feed unavailable before 2019; header-only stream may require simulator compatibility fix. No financial replay executed.','cutoff_exclusive':'2019-01-01T00:00:00Z','inputs':results}
(D/'input_audit.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
