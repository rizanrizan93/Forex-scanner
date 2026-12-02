import json,gzip,glob,datetime,math,statistics,hashlib
from pathlib import Path
from collections import Counter
P=Path(__file__).parent
arms=(35,50,65,70,75,100)
D={}
for f in glob.glob(str(P/'runs/r3*/*.json.gz')):
 j=json.load(gzip.open(f,'rt'));s=j['Summary'];name=s['cfg']['Name'];cost=s['cfg']['Cost']
 if 'PERSISTENT' in name or 'M080' in name:continue
 m=100 if 'REFERENCE' in name else int(name.split('_M')[1].split('_')[0]);v={}
 for x in j['Ledger']:
  key=(x['Entry'],x['Symbol'],x['Origin']);assert key not in v
  v[key]=(x['Exit'],x['Pnl']/(x['BalanceAfter']-x['Pnl']))
 D[(m,cost)]=v
assert set(D)=={(m,c) for m in arms for c in (1,2)}
keys=sorted(D[(100,1)]);assert all(set(v)==set(keys) for v in D.values());assert len(keys)==94
# Verify basket sequence is nonoverlapping across all arm/cost combinations.
overlaps=[(k,next_k,max(D[m,c][k][0] for m in arms for c in (1,2))) for k,next_k in zip(keys,keys[1:]) if max(D[m,c][k][0] for m in arms for c in (1,2))>=next_k[0]]
print("nonsequential transitions",len(overlaps),overlaps[:5])
def date(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def metrics(rs):
 log=0;peak=0;dd=0
 for r in rs:log+=math.log1p(r);peak=max(peak,log);dd=max(dd,1-math.exp(log-peak))
 return log,dd

def run(data,ks,default=35,min_samples=15,lookback=730):
 choices=[];returns={1:[],2:[]}
 for k in ks:
  now=date(k[0]);hist=[p for p in ks if p[0]<k[0] and max(data[m,c][p][0] for m in arms for c in (1,2))<k[0] and (now-date(max(data[m,c][p][0] for m in arms for c in (1,2)))).days<=lookback]
  best=default;score=-math.inf
  if len(hist)>=min_samples:
   for m in arms:
    a=[metrics([data[m,c][p][1] for p in hist]) for c in (1,2)]
    if max(x[1] for x in a)>=.4:continue
    s=min(x[0]-1.5*x[1] for x in a)
    if s>score and s>0:best,score=m,s
  choices.append((k,best,len(hist)))
  for c in (1,2):returns[c].append((data[best,c][k][0],data[best,c][k][1]))
 return choices,{c:[r for _,r in sorted(v)] for c,v in returns.items()}
ch,rs=run(D,keys);out={'classification':'FIXED_BASKET_WALK_FORWARD_PROXY_NOT_NATIVE; matched settled normalized returns on previously executed native arms; some cross-arm settlement overlap; no capital overlap accounting; actual wallet sizing, fill, floating drawdown and market paths not re-executed. Reused development history, not independent OOS','keys':len(keys),'nonsequential_transitions':len(overlaps),'arms':arms,'selection':'prior fully settled across all arms/costs, rolling 730 days, min15; maximize worst cost log growth minus 1.5 closed DD subject to closed DD <40%; coldstart 0.35','choices':Counter(x[1] for x in ch),'checks':0,'results':{}}
for n in (20,40,60,80):
 assert run(D,keys[:n])[0]==ch[:n];alt={a:{k:(v[0],v[1] if i<n else v[1]*.1) for i,(k,v) in enumerate((k,D[a][k]) for k in keys)} for a in D};assert run(alt,keys)[0][:n]==ch[:n];out['checks']+=2
for c in (1,2):
 l,dd=metrics(rs[c]);out['results'][c]={'ending_proxy':5000*math.exp(l),'closed_dd_proxy_pct':100*dd,'fixed_arms':{m:{'ending_proxy':5000*math.exp(metrics([v[1] for v in sorted(D[m,c].values())])[0]),'closed_dd_proxy_pct':100*metrics([v[1] for v in sorted(D[m,c].values())])[1]} for m in arms}}
out['decisions']=[{'entry':k[0],'symbol':k[1],'origin':k[2],'m':m,'n_prior':n} for k,m,n in ch]
(P/'P4_FIXED_BASKET_WALKFORWARD.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='decisions'}));
