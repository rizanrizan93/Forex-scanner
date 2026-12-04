"""CP47 fixed source library diagnostic; not independent OOS or prospective family selection."""
from pathlib import Path
import sys,json,hashlib,shutil
import pandas as pd,numpy as np
R=Path(__file__).resolve().parent; P=R/'cp46';sys.path.insert(0,str(P))
from match_m10 import low_tf,pack,DT
from recover9 import gen
sha=lambda b:hashlib.sha256(b).hexdigest()
full_end=int(pd.Timestamp('2026-11-13T03:00:00Z').value//60_000_000_000)
early_end=int(pd.Timestamp('2019-01-01T00:00:00Z').value//60_000_000_000)
O=R/'profiles/SOURCE11_EARLY2500';(O/'seed').mkdir(parents=True,exist_ok=True)
C=P/'profiles/EARLY2500';cfg=json.loads((C/'frozen_profile.json').read_text());cfg[0]['Seed']['Base']=40048;cfg[0]['Seed']['Modules']=[m for m in cfg[0]['Seed']['Modules'] if m['Id']>=6];(O/'frozen_profile.json').write_text(json.dumps(cfg,indent=2)+'\n');shutil.copy2(C/'seed/gate_D1_756.txt',O/'seed/gate_D1_756.txt')
audit={}
for sid,name,mods in [(0,'eur',[6,7,9]),(1,'xau',[8])]:
    if len(sys.argv)>1 and sid!=int(sys.argv[1]):continue
    cols=['timestamp','open','high','low','close']+(['spread'] if sid else [])
    def read(path):
        d=pd.read_csv(path,usecols=cols,parse_dates=['timestamp'],date_format='ISO8601').set_index('timestamp');assert d.index.is_monotonic_increasing and d.index.is_unique;return d
    d=read(R/'inputs'/f'{name}_2012_2026.csv');d=d[d.index<pd.Timestamp(full_end,unit='m',tz='UTC')];pr=read(Path('/mnt/data/cp46')/f'{name}_physical2019.csv');assert pr.index.max()<pd.Timestamp(early_end,unit='m',tz='UTC')
    raw=low_tf(d,full_end);pre=low_tf(pr,early_end)
    old=np.fromfile(C/f'seed/base40046_symbol{sid}.bin',DT);parts=[old[(old['trend']>>8)>=10]] # CP44 source-only family 10-16, verified in its archive
    for mod in mods:
        if mod==9:r=gen(d,full_end);s=gen(pr,early_end)
        else:
            key=(10,1 if mod==6 else -1,12,'sweep','trend' if mod==8 else 'range');con=(1.25,5.,240) if mod==7 else (1.25,8.,480)
            r=pack(d,raw[key],sid,mod,con);s=pack(pr,pre[key],sid,mod,con)
        assert r[r['t']<early_end].tobytes()==s.tobytes(),mod
        q=old[(old['trend']>>8)==mod];parts.append(r);audit[str(mod)]={'generated_full':len(r),'generated_prefix':len(s),'archive_rows':len(q),'archive_exact':q.tobytes()==s.tobytes(),'physical_prefix_exact':True,'prefix_sha256':sha(s.tobytes()),'full_sha256':sha(r.tobytes())};print(mod,audit[str(mod)],flush=True)
    p=np.concatenate(parts);p=p[np.lexsort((p['trend'],p['t']))];p.tofile(O/'seed'/f'base40048_symbol{sid}.bin');audit[name]={'rows':len(p),'sha256':sha(p.tobytes()),'cp44_source_rows':len(parts[0])};del d,pr,raw,pre,old,parts,p
(R/('source11_audit_'+sys.argv[1]+'.json' if len(sys.argv)>1 else 'source11_audit.json')).write_text(json.dumps(audit,indent=2)+'\n');print('SOURCE11_BUILD_PASS',flush=True)
