import csv,math,statistics,datetime,json,hashlib
from pathlib import Path
from collections import Counter,defaultdict
P=Path(__file__).parent
DAY=86400

def load(sym):
 with (P/f'{sym}_daily.csv').open() as f:
  return [(int(r['day']),float(r['high']),float(r['close']),float(r['low'])) for r in csv.DictReader(f) if int(r['count'])>=600]

def flags(d):
 e={n:[] for n in (20,30,60,100,200)};cl=[];hi=[];returns=[];logreturns=[];early=[];strict=[];stress=[];out=[]
 for i,(day,h,c,l) in enumerate(d):
  for n,x in e.items():x.append(c if i==0 else x[-1]+(c-x[-1])*2/(n+1))
  a=i>=229 and e[30][-1]<e[100][-1] and c<e[100][-1] and e[100][-1]<e[100][i-20]
  s=i>=229 and e[60][-1]<e[200][-1] and c<e[200][-1] and e[200][-1]<e[200][i-30]
  if i:returns.append(c/cl[-1]-1);logreturns.append(math.log(c/cl[-1]))
  sd=statistics.stdev(returns[-20:]) if len(returns)>=20 else 0
  v=i>=80 and e[20][-1]<e[60][-1] and c<e[60][-1] and c/max(hi[-60:])-1 < -3*sd
  early.append(a);strict.append(s);stress.append(v)
  regime='UNKNOWN'
  if i>=229:
   sdlog=statistics.stdev(logreturns[-20:]);fast=e[20][-1];mid=e[60][-1];slow=e[200][-1];r5=c/cl[-5]-1;r20=c/cl[-20]-1;dd=c/max(hi[-60:])-1
   persistent=mid<slow and c<slow and slow<e[200][i-30]
   if persistent and logreturns[-1]<-max(.025,3*sdlog):regime='CAPITULATION'
   elif persistent and c>fast and r5>max(.01,sdlog*2):regime='RALLY'
   elif persistent and fast<mid and r20< -max(.04,sdlog*4):regime='ACCELERATING'
   elif persistent:regime='PERSISTENT'
   elif fast<mid and c<mid and dd< -max(.02,sdlog*3):regime='EARLY'
   elif c>slow and fast>mid and slow>e[200][i-30]:regime='RECOVERY'
   else:regime='SIDEWAYS'
  out.append((day+1,bool(a and len(early)>=30 and sum(early[-30:])>=20),bool(s and len(strict)>=30 and sum(strict[-30:])>=20),bool(v and len(stress)>=20 and sum(stress[-20:])>=12),regime))
  cl.append(c);hi.append(h)
 return out

def stats(vals):
 return {'n':len(vals),'mean_short_return_pct':round(statistics.mean(vals)*100,6),'positive_pct':round(sum(x>0 for x in vals)/len(vals)*100,3)} if vals else {'n':0,'mean_short_return_pct':None,'positive_pct':None}

result={'classification':'Historical D1 feature and gate diagnostic, not executable order replay; forward returns are ex-post labels only; no cost/floating DD/portfolio results','symbols':{},'prefix_tests':0}
for sym in ['XAU','EUR','BTC']:
 d=load(sym);g=flags(d);assert len(d)=={'XAU':3874,'EUR':3895,'BTC':2873}[sym]
 for n in [230,500,1000,len(d)//2,len(d)-100]:
  assert flags(d[:n])==g[:n];altered=d[:n]+[(t,h*2,c*2,l*2) for t,h,c,l in d[n:]];assert flags(altered)[:n]==g[:n];result['prefix_tests']+=2
 regimes=Counter(x[4] for x in g);transitions=sum(a[4]!=b[4] for a,b in zip(g,g[1:]));diag={}
 for tag,lo,hi in [('2012-2018',2012,2018),('2019-2022',2019,2022),('2023-2026',2023,2026)]:
  di={}
  for key,fn in [('early',lambda x:x[1]),('persistent',lambda x:x[2]),('drawdown',lambda x:x[3]),('drawdown_plus_veto',lambda x:x[3] and x[4] in ['EARLY','PERSISTENT','ACCELERATING']),('persistent_plus_veto',lambda x:x[2] and x[4] in ['EARLY','PERSISTENT','ACCELERATING'])]:
   ii=[i for i,x in enumerate(g) if lo<=datetime.date.fromtimestamp(x[0]*DAY).year<=hi and fn(x)]
   di[key]={'days':len(ii),'returns':{str(h):stats([1-d[i+h][2]/d[i][2] for i in ii if i+h<len(d) and datetime.date.fromtimestamp(d[i+h][0]*DAY).year<=hi]) for h in (1,5,20)}}
  diag[tag]=di
 result['symbols'][sym]={'days':len(g),'gate_counts':dict(early=sum(x[1] for x in g),persistent=sum(x[2] for x in g),drawdown=sum(x[3] for x in g)),'regimes':dict(regimes),'transitions':transitions,'diagnostic':diag,'daily_sha256':hashlib.sha256((P/f'{sym}_daily.csv').read_bytes()).hexdigest()}
(P/'P1_DAILY_REGIME_AUDIT.json').write_text(json.dumps(result,indent=2)+'\n')
print('prefix checks',result['prefix_tests']);
for s,v in result['symbols'].items():
 print(s,v['days'],v['gate_counts'],v['regimes'], 'transitions',v['transitions']);
 for period,di in v['diagnostic'].items():print(period, {k:(val['days'],val['returns']['5']) for k,val in di.items() if k in ('persistent','drawdown','drawdown_plus_veto')})
