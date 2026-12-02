"""Generate a predeclared synthetic M1 stress path from 2019 warmup and 2020 bars.
Price construction uses whole source-day close ONLY as scenario generator, never as
an input feature. Not historical performance or a forecast. No frozen seed tapes.
"""
import csv,math,datetime as dt,itertools,json,hashlib,sys
from pathlib import Path
P=Path(__file__).parent
FILES={'XAUUSD':'xau_2012_2026.csv','EURUSD':'eur_2012_2026.csv','BTCUSD':'BTCUSD_M1.csv'}
DRIFT={'XAUUSD':[-.003,.006,-.0025,-.1,.003],'EURUSD':[-.0015,.0025,-.001,-.04,.001],'BTCUSD':[-.004,.01,-.004,-.25,.005]}
def scenario(day):
 if day<'2020-05-01':return 0
 if day<'2020-06-01':return 1
 if day<'2020-10-01':return 2
 if day<'2020-10-06':return 3
 return 4

def build(sym,out):
 src=P/'native_inputs'/FILES[sym];dest=out/FILES[sym];n=0;last_src=None;last_target=None;stats={};firstshock=True
 with src.open(newline='') as f,dest.open('w',newline='') as w:
  r=csv.reader(f);writer=csv.writer(w,lineterminator='\n');writer.writerow(next(r))
  rows=itertools.takewhile(lambda row:row[0]<'2021-01-01',itertools.dropwhile(lambda row:row[0]<'2019-01-01',r))
  for day,items in itertools.groupby(rows,key=lambda a:a[0][:10]):
   items=list(items);close=float(items[-1][4]);prior_src=last_src or float(items[0][1]);prior_target=last_target or prior_src
   if day<'2020-01-01':
    writer.writerows(items);last_src=close;last_target=close;n+=len(items);continue
   phase=scenario(day);drift=DRIFT[sym][phase]
   if phase==3:
    if firstshock:firstshock=False
    else:drift=DRIFT[sym][2]
   orig_log=math.log(close/prior_src);target=prior_target*math.exp(drift+.35*orig_log);lo=math.log(prior_target/prior_src);hi=math.log(target/close)
   for i,row in enumerate(items):
    # Spread stress through the first shock bar; all OHLC in a bar scale equally.
    fac=math.exp(lo+(hi-lo)*(i+1)/len(items));price=[float(row[k])*fac for k in range(1,5)];assert min(price)>0 and price[2]<=min(price[0],price[3])<=max(price[0],price[3])<=price[1]
    row[1:5]=[format(x,'.12g') for x in price]
    if sym=='XAUUSD':row[5]=format(float(row[5])*(2 if phase==3 else 1),'.12g');row[7]='0';row[8]='0'
    writer.writerow(row)
   last_src=close;last_target=target;n+=len(items);st=stats.setdefault(str(phase),{'start':prior_target,'end':target,'days':0});st['end']=target;st['days']+=1
 return {'rows':n,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'segments':stats}
if __name__=='__main__':
 out=P/'synthetic_2019_2020'/'native_inputs';out.mkdir(parents=True,exist_ok=True);manifest={}
 for sym in FILES:
  manifest[sym]=build(sym,out);print(sym,manifest[sym],flush=True)
 (out.parent/'MANIFEST.json').write_text(json.dumps({'classification':'synthetic stress, 2019 warmup + 2020 scenario with predeclared phases, no actual historical performance','residual_daily_log_return_weight':.35,'drifts':DRIFT,'inputs':manifest},indent=2)+'\n')
