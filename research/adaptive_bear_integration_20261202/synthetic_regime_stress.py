import math,json,random,hashlib,contextlib,io
from pathlib import Path
from collections import Counter
with contextlib.redirect_stdout(io.StringIO()):
 from daily_audit import flags
P=Path(__file__).parent
rng=random.Random(20261202)
segments=[('warmup_bull',360,.0012,.003),('early_bear',80,-.002,.004),('persistent_bear',260,-.003,.005),('bear_rally',22,.012,.004),('bear_resume',200,-.0035,.005),('capitulation',3,-.09,.002),('sideways',180,0,.002),('recovery',300,.003,.004)]
data=[];bounds=[];price=100;day=21000
for name,n,drift,noise in segments:
 a=len(data)
 for i in range(n):
  price*=math.exp(drift+rng.uniform(-noise,noise));data.append((day,price*1.003,price,price*.997));day+=1
 bounds.append((name,a,len(data)))
g=flags(data);checks={}
for scale in (0.01,10,100):
 h=flags([(d,hi*scale,c*scale,lo*scale) for d,hi,c,lo in data]);assert h==g;checks[f'price_scale_{scale}']=True
h=flags([(d+3650,hi,c,lo) for d,hi,c,lo in data]);assert [(d-3650,*v) for d,*v in h]==g;checks['date_shift']=True
for n in (360,440,700,722,922,925,1105):
 assert flags(data[:n])==g[:n];assert flags(data[:n]+[(d,h*3,c*3,l*3) for d,h,c,l in data[n:]])[:n]==g[:n];checks[f'prefix_{n}']=True;checks[f'future_mutation_{n}']=True
out={'classification':'synthetic feature stress only, not trading or portfolio simulation; regime labels are scenario inputs, not ground truth','seed':20261202,'checks':checks,'segments':{}}
for name,a,b in bounds:
 v=g[a:b];out['segments'][name]={'days':b-a,'labels':dict(Counter(x[4] for x in v)),'strict_gate_days':sum(x[2] for x in v),'draw_gate_days':sum(x[3] for x in v),'first_bear_label_day':next((i+1 for i,x in enumerate(v) if x[4] in ('EARLY','PERSISTENT','ACCELERATING')),None),'first_recovery_label_day':next((i+1 for i,x in enumerate(v) if x[4]=='RECOVERY'),None)}
print(json.dumps(out,indent=2));(P/'P4_SYNTHETIC_REGIME_STRESS.json').write_text(json.dumps(out,indent=2)+'\n')
