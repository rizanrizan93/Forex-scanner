'''R10 V2 partial fixed-ledger reconstruction. Recovered data only; not native.'''
import os
import sys,math,csv,json,zipfile
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(os.environ.get('RIZAN_OUT_DIR','.')).resolve()));from r10_core import load,P,utc
O=Path(os.environ.get('RIZAN_OUT_DIR','.'))/'holdgap'; A={'XAUUSD':(.00012,.00005,1,100000,.02),'EURUSD':(.000055,.00002,1000,10000000,.005),'BTCUSD':(.0004,.0003,.01,3200,.02)}
Z=Path(os.environ.get('RIZAN_RAW_DIR','./raw'))/'RIZAN_BTC2325_REPLAY_REPRODUCIBLE_2019_2026.zip'
p=P[0][1]
def dt(s):return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
def sim(j,extra,c,syms):
 core=j['Ledger']; ev=[]; tapes=[core,extra]; symbols=['core','oldBTC']+list(syms)
 for s in syms:
  rows=[r for r in csv.DictReader(open(O/f'{s}_tape.csv')) if r['entry'][:4]>='2019'];tapes.append(rows)
 for k,rows in enumerate(tapes):
  for i,r in enumerate(rows):
   e,x=(utc(r['Entry']),utc(r['Exit'])) if k==0 else ((utc(r['entry_utc']),utc(r['exit_utc'])) if k==1 else (dt(r['entry']),dt(r['exit'])))
   ev.extend([(e,1,k,i),(x,0,k,i)])
 cash=peak=orig=100.;dd=gp=gn=0.;openp={};cnt=[0]*len(tapes);pnlasset=[0.]*len(tapes);months={};coreopen={s:0 for s in A};oldbusy=False;newbusy=set();riskopen=marginopen=0.;first1000=None
 for t,entry,k,i in sorted(ev):
  r=tapes[k][i];key=k,i
  if entry:
   if cash<=0:continue
   d=1-cash/peak
   if k==0:
    sym=r['Symbol'];phase=p[3] if cash<1000 else p[4] if cash<100000 else p[5];guard=p[7] if d>=p[6] else 1.;scale=p[{'XAUUSD':0,'EURUSD':1,'BTCUSD':2}[sym]];v=float(r['Pnl'])/orig*cash*phase*scale*guard;openp[key]=(v,0,0,sym);coreopen[sym]+=1
   elif k==1:
    if oldbusy or 'BTCUSD' in newbusy or d>=p[9]:continue
    px=float(r['entry_px']);risk=abs(px-float(r['stop_px']))+px*(.0005+.0012*c);q=math.floor(min(cash*p[8]/risk,cash*.1*200/px,3200)*100)/100
    if q<.01:continue
    openp[key]=(float(r['pnl_usd'])/float(r['btc_qty'])*q,0,0,'BTCUSD');oldbusy=True
   else:
    sym=symbols[k];fee,fund,step,cap,rr=A[sym]
    if coreopen[sym] or sym in newbusy or (sym=='BTCUSD' and oldbusy) or d>=p[6]:continue
    px=float(r['entry_px']);rk=float(r['risk'])+2*fee*c*px
    q=math.floor(min(cash*rr/rk,max(0,cash*.05-riskopen)/rk,cash*.1*200/px,max(0,cash*.15-marginopen)*200/px,cap)/step)*step
    if q<step:continue
    v=(float(r['gross'])-c*(fee*(px+float(r['exit_px']))+fund*px*float(r['days'])))*q
    risk=q*rk;mg=q*px/200;openp[key]=(v,risk,mg,sym);riskopen+=risk;marginopen+=mg;newbusy.add(sym)
  else:
   if key in openp:
    v,risk,mg,sym=openp.pop(key);cash+=v;peak=max(peak,cash);dd=max(dd,1-cash/peak);cnt[k]+=1;pnlasset[k]+=v;gp+=max(v,0);gn+=max(-v,0);m=t.strftime('%Y-%m');months[m]=months.get(m,0)+1
    if first1000 is None and cash>=1000:first1000=t.isoformat()
    if k==0:coreopen[sym]-=1
    elif k==1:oldbusy=False
    else:riskopen-=risk;marginopen-=mg;newbusy.remove(sym)
   if k==0:orig+=float(r['Pnl'])
 return dict(balance=cash,closedDD=dd*100,counts=dict(zip(symbols,cnt)),pnl=dict(zip(symbols,pnlasset)),PF=gp/gn,monthlyMean=sum(cnt)/94,monthly=months,first1000=first1000,open=len(openp))
res=[]
with zipfile.ZipFile(Z) as z:
 for c in [1,2]:
  j,e=load(z,c)
  for syms in [[],['XAUUSD'],['BTCUSD'],['XAUUSD','BTCUSD']]:
   a=sim(j,e,c,syms);a.update(cost=c,addons=syms);res.append(a);print(c,syms,{k:v for k,v in a.items() if k!='monthly'})
(O/'HYBRID_RESULTS.json').write_text(json.dumps({'status':'PARTIAL_APPROX_FIXED_LEDGER_NOT_NATIVE','limitations':'EUR 2019+ unavailable; XAU source ends 2026-01-02, BTC addon signals cutoff 2026-04-01. Reconstructed risk/fee/gap rules, old BTC risk/margin excluded from new addon budget, no core aggregate margin, no actual floating DD. No exact addon parity.','results':res},indent=2))
