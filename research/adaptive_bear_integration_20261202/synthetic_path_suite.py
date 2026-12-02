"""Four predeclared joint block-resampled daily-shock scenarios, applied to M1.
Actual native tests consume generated paths; no calibration or forecasting claim.
The source whole-day closes are used by the exogenous path generator, not by signal logic.
"""
import csv,math,datetime as dt,itertools,json,hashlib,sys,random
from pathlib import Path
P=Path(__file__).parent
FILES={'XAUUSD':'xau_2012_2026.csv','EURUSD':'eur_2012_2026.csv','BTCUSD':'BTCUSD_M1.csv'}
SHORT={'XAUUSD':'XAU','EURUSD':'EUR','BTCUSD':'BTC'}
MODES={
 'sustain_bear':{'seed':202612021,'weight':.65,'drifts':[(-.0025,-.001,-.0035)]*4,'gap':('2020-10-01',(-.08,-.035,-.18))},
 'bear_whipsaw':{'seed':202612022,'weight':1.0,'drifts':[(-.003,-.0015,-.004),(.003,.0015,.005),(-.003,-.001,-.005),(.003,.001,.006)],'gap':('2020-07-01',(-.05,-.02,-.12))},
 'volatile_range':{'seed':202612023,'weight':1.4,'drifts':[(0,0,0)]*4,'gap':('2020-10-01',(-.035,-.02,-.12))},
 'bull_late_crash':{'seed':202612024,'weight':.8,'drifts':[(.002,.0008,.004),(.002,.0008,.004),(.001,.0005,.002),(-.004,-.0015,-.006)],'gap':('2020-10-01',(-.12,-.04,-.30))},
}

def read_returns(sym):
 out={};prev=None
 with (P/f'{SHORT[sym]}_daily.csv').open() as f:
  for r in csv.DictReader(f):
   d=(dt.date(1970,1,1)+dt.timedelta(days=int(r['day']))).isoformat();c=float(r['close']);count=int(r['count'])
   if count<600:continue
   if prev is not None and '2020-01-01'<=d<'2021-01-01':out[d]=math.log(c/prev)
   prev=c
 return out

def shocks(cfg):
 rs=[read_returns(s) for s in FILES];days=sorted(set.intersection(*(set(x) for x in rs)));assert len(days)>150
 pool=[tuple(r[d] for r in rs) for d in days];means=[sum(x[k] for x in pool)/len(pool) for k in range(3)];pool=[tuple(x[k]-means[k] for k in range(3)) for x in pool]
 rng=random.Random(cfg['seed']);seq=[]
 while len(seq)<366:
  i=rng.randrange(0,len(pool)-4);seq.extend(pool[i:i+5])
 dates=[(dt.date(2020,1,1)+dt.timedelta(days=i)).isoformat() for i in range(366)]
 return dict(zip(dates,seq)),len(pool)

def build(sym,out,cfg,rs):
 k=list(FILES).index(sym);src=P/'native_inputs'/FILES[sym];dest=out/FILES[sym];n=0;last_src=None;last_target=None;stats={}
 with src.open(newline='') as f,dest.open('w',newline='') as w:
  r=csv.reader(f);writer=csv.writer(w,lineterminator='\n');writer.writerow(next(r))
  rows=itertools.takewhile(lambda row:row[0]<'2021-01-01',itertools.dropwhile(lambda row:row[0]<'2019-01-01',r))
  for day,items in itertools.groupby(rows,key=lambda a:a[0][:10]):
   items=list(items);close=float(items[-1][4]);prior_src=last_src or float(items[0][1]);prior_target=last_target or prior_src
   if day<'2020-01-01':writer.writerows(items);last_src=close;last_target=close;n+=len(items);continue
   quarter=(int(day[5:7])-1)//3;gap=cfg['gap'][1][k] if day==cfg['gap'][0] else 0.;drift=cfg['drifts'][quarter][k];target=prior_target*math.exp(drift+cfg['weight']*rs[day][k]+gap);lo=math.log(prior_target/prior_src)+gap;hi=math.log(target/close)
   for i,row in enumerate(items):
    fac=math.exp(lo+(hi-lo)*(i+1)/len(items));price=[float(row[q])*fac for q in range(1,5)];assert min(price)>0 and price[2]<=min(price[0],price[3])<=max(price[0],price[3])<=price[1];row[1:5]=[format(x,'.12g') for x in price]
    if sym=='XAUUSD':row[5]=format(float(row[5])*(3 if gap else 1),'.12g');row[7]='0';row[8]='0'
    writer.writerow(row)
   last_src=close;last_target=target;n+=len(items);st=stats.setdefault(str(quarter),{'start':prior_target,'end':target,'days':0});st['end']=target;st['days']+=1
 return {'rows':n,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'quarters':stats}
if __name__=='__main__':
 name=sys.argv[1];cfg=MODES[name];rs,n=shocks(cfg);out=P/'synthetic_suite'/name/'native_inputs';out.mkdir(parents=True,exist_ok=True);manifest={}
 for sym in FILES:manifest[sym]=build(sym,out,cfg,rs);print(sym,manifest[sym],flush=True)
 (out.parent/'MANIFEST.json').write_text(json.dumps({'classification':'predeclared exogenous joint block-sampled synthetic M1 path; not a forecast','name':name,'config':cfg,'common_return_days':n,'block_size_days':5,'inputs':manifest},indent=2)+'\n')
