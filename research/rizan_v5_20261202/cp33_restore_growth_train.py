#!/usr/bin/env python3
"""Restore CP13/CP18 physical 2020 inputs byte-exact; not a replay."""
from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parent
D=P/'growth_train_2020';D.mkdir(exist_ok=False)
ref={'XAU':('xau_2012_2026.csv',b'2018-01-01',1060697,'bb95e0e950a7e04c3a1680de28335e2a55a3b8239dfc13bcb9e53afdca0533b7'),'EUR':('eur_2012_2026.csv',b'2018-01-01',1117352,'83ae369c601a5828b8c61f4ce6c3b963e61aa9ccc467001d2ccec2aeafa85581'),'BTC':('BTCUSD_M1.csv',b'2019-01-01',1052640,'7721c3ba7bf628ace7cb475bd34d33e7fe989a636922a1827cb4c11884678c84')}
results={}
for sym,(name,start,expected_n,expected_h) in ref.items():
    out=D/name
    n=0
    with (P/'native_inputs'/name).open('rb') as src,out.open('xb') as dest:
        dest.write(next(src));last=b''
        for line in src:
            day=line[:10]
            if day<start:continue
            if day>=b'2021-01-01':break
            stamp=line.split(b',',1)[0];assert stamp>last;last=stamp
            dest.write(line);n+=1
    with out.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
    results[sym]={'rows':n,'sha256':h,'expected':expected_h,'match':n==expected_n and h==expected_h}
    print(sym,results[sym],flush=True)
    assert results[sym]['match']
p=json.loads((P/'profile/frozen_profile.json').read_bytes());p[0].update(Year=2020,EndYear=2020,Seed=None,Addon=None)
b=(json.dumps(p,indent=2)+'\n').encode();h=hashlib.sha256(b).hexdigest();assert h=='86254cba0549eabdf7f9e69070ec48a2a7640898845b92d110914782478e9ff5'
(D/'profile.json').write_bytes(b);results['profile']={'sha256':h,'match':True}
(D/'input_audit.json').write_text(json.dumps(results,indent=2)+'\n')
print('TRAIN_2020_INPUT_PARITY_PASS',flush=True)
