'''Exploratory sensitivity on reconstructed tapes; not original parity or native replay.'''
import os
import json,zipfile,itertools,sys
from pathlib import Path
O=Path(os.environ.get('RIZAN_OUT_DIR','.')); g={'__name__':'grid'};exec((O/'hybrid.py').read_text().split('res=[]\nwith zipfile')[0],g)
levels=[0,.0025,.005,.01,.015,.02,.025,.03];rows=[]
with zipfile.ZipFile(g['Z']) as z:
 data={c:g['load'](z,c) for c in (1,2)}
 for mode in ('exitgap','holdgap'):
  g['O']=O if mode=='exitgap' else O/'holdgap'
  for x,b in itertools.product(levels,levels):
   for s,r in [('XAUUSD',x),('BTCUSD',b)]:g['A'][s]=(*g['A'][s][:-1],r)
   syms=[s for s,r in [('XAUUSD',x),('BTCUSD',b)] if r]
   results=[]
   for c in (1,2):
    a=g['sim'](*data[c],c,syms);results.append({k:v for k,v in a.items() if k!='monthly'})
   rows.append(dict(gap=mode,xauRisk=x,btcRisk=b,normal=results[0],stress=results[1]))
valid=[r for r in rows if max(r['normal']['closedDD'],r['stress']['closedDD'])<60 and min(r['normal']['monthlyMean'],r['stress']['monthlyMean'])>=15]
res={'status':'EXPLORATORY_PARTIAL_FIXED_LEDGER','cases':len(rows),'evaluations':2*len(rows),'passed':len(valid),'bestNormal':max(rows,key=lambda r:r['normal']['balance']),'bestQualifiedNormal':max(valid,key=lambda r:r['normal']['balance']) if valid else None,'bestQualifiedStress':max(valid,key=lambda r:r['stress']['balance']) if valid else None,'rows':rows}
(O/'RISK_GRID_RESULTS.json').write_text(json.dumps(res,indent=2));print(json.dumps({k:v for k,v in res.items() if k!='rows'},indent=2))
