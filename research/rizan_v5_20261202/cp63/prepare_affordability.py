from pathlib import Path
import json,numpy as np,pandas as pd,gzip,hashlib
from prepare import DT
P=Path(__file__).parent;D=P/'canonical_prefix';S=P/'legacy_source';lock=json.loads((S/'freeze10512/FREEZE_LOCK.json').read_text());p=json.loads((S/'native_runs/asia_refine_b1/profiles.json').read_text())[0];mods={x['Id']:x for x in p['Seed']['Modules'] if x['Id'] in lock['base_modules']};mods.update({k:dict(Id=k,Sl=2,Tp=5,Hold=4,Risk=2) for k in range(10,17)})
RISKS=np.array([.02,.03,.04,.05]);STOPS=[.35,.75,1.25];audit={};allcfg={}
for base,arm in [(40634,'UNMASK_FIXED'),(40635,'MINLOT_ADAPT')]:
 outmods={};changed=0;rows=0;per={}
 for s,name in enumerate(['eur','xau']):
  raw=np.frombuffer(gzip.decompress((S/f'native_seed/base8400_symbol{s}.bin.gz').read_bytes()),DT);raw=raw[np.isin(raw['trend']>>8,lock['base_modules'])];assert hashlib.sha256(raw.tobytes()).hexdigest()==lock['base'][str(s)]['sha256']
  extra=np.fromfile(D/f'seed/base40631_symbol{s}.bin',DT);q=np.concatenate([raw,extra]);q=q[np.lexsort((q['trend'],q['t']))];orig=q['trend']>>8
  if arm=='MINLOT_ADAPT':
   d=pd.read_csv(D/f'{name}_2012_2026.csv',usecols=['timestamp','open']+(['spread'] if s else []));t=pd.to_datetime(d.timestamp,utc=True).astype('datetime64[ns, UTC]').array.asi8//60000000000;ix=np.searchsorted(t,q['t']);assert np.all(t[ix]==q['t']);price=d.open.to_numpy()[ix];sp=(d.spread.to_numpy()[ix] if s else np.full(len(q),.00010))*2;slip=.10 if s else .00002;fee=.06 if s else .00006;unit=1 if s else 1000
   for j,r in enumerate(q):
    m=int(orig[j]);conf=mods[m];side=int(r['side']);entry=price[j]+(sp[j] if side==1 else 0)+side*slip;anchor=r['anchor']+(sp[j] if side==-1 else 0);dist=max(STOPS[conf['Sl']]*r['atr'],side*(entry-anchor),.5 if s else .00005);riskunit=dist+2*fee+slip;entrycost=sp[j]+slip+fee
    # Minimum executable nominal risk at $100 before native guard. Keep original tier
    # if not affordable within runtime 5% module ceiling. Native authority still decides.
    req=unit*riskunit/(100-unit*entrycost)*1.05 if 100>unit*entrycost else 1
    feas=np.flatnonzero(RISKS>=req)
    ri=conf['Risk'];new=ri if not len(feas) else max(ri,int(feas[0]));new=min(new,3)
    if new!=ri:changed+=1;per[str(m)]=per.get(str(m),0)+1
    new_id=m*5+new+100;q['trend'][j]=(int(r['trend'])&255)+(new_id<<8);outmods[new_id]=dict(conf,Id=new_id,Risk=new)
  else:outmods.update(mods)
  q=q[np.lexsort((q['trend'],q['t']))];q.tofile(D/f'seed/base{base}_symbol{s}.bin');rows+=len(q)
 profile=json.loads((P/'input/profile.json').read_text())[0];profile['Id']=arm;profile['Seed']['Base']=base;profile['Seed']['Modules']=list(outmods.values());(D/f'{arm}.json').write_text(json.dumps([profile],indent=2)+'\n');audit[arm]={'rows':rows,'changed_risk_tier':changed,'changes_per_family':per,'modules':len(outmods),'classification':'Archived base source membership historically selected, no extra admission mask. $100 fixed feasibility reference, not dynamic equity or broker parity.'}
(P/'affordability_prereg.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit,indent=2))
