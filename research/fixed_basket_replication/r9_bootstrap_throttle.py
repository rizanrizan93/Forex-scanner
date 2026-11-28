"""Fixed-ledger sensitivity, not native execution. Supply the private archive locally.
Monte Carlo resamples closed end-of-day returns in 20/60 calendar-day blocks,
2,000 paths per selected case and horizon, paired seed 291129.
"""
import sys,zipfile,json,math
from r9_recovery_screen import P,load,utc
import numpy as np
def run(j,extra,c,p,factor,limit):
    events=[];core=j['Ledger']
    for kind,rows in enumerate([core,extra]):
        for i,r in enumerate(rows):
            a,b=(r['Entry'],r['Exit']) if kind==0 else (r['entry_utc'],r['exit_utc'])
            events.extend([(utc(a),1,kind,i),(utc(b),0,kind,i)])
    cash=peak=original=100.;dd=0.;daily={};first60=None;troughAt=None;peakAt=None;boosted=False;first1k=None;openp={};busy=n=accepted=0;pfp=pfn=0.
    for t,entry,k,i in sorted(events):
        key=(k,i)
        if entry:
            if cash<=0:continue
            d=1-cash/peak
            if not k:
                r=core[i];base=original
                phase=p[3] if cash<1000 else p[4] if cash<100000 else p[5]
                scale=p[{'XAUUSD':0,'EURUSD':1,'BTCUSD':2}[r['Symbol']]]
                guard=p[7] if d>=p[6] else 1.
                if not boosted and cash<limit: phase*=factor
                openp[key]=float(r['Pnl'])/base*cash*phase*scale*guard
            else:
                if busy or d>=p[9]:continue
                r=extra[i];px=float(r['entry_px']);stop=float(r['stop_px'])
                cost=abs(px-stop)+px*(.0005+.0012*c)
                q=math.floor(min(cash*p[8]/cost,cash*.1*200/px,3200)*100)/100
                if q<.01:continue
                openp[key]=float(r['pnl_usd'])/float(r['btc_qty'])*q;busy=1;accepted+=1
        elif key in openp:
            pnl=openp.pop(key);cash+=pnl
            if cash>peak:peak=cash;peakAt=t
            if cash>=limit:boosted=True
            if cash>=1000 and first1k is None:first1k=str(t)
            d=1-cash/peak
            if d>=.60 and first60 is None:first60=str(t)
            if d>dd:dd=d;troughAt=dict(at=str(t),cash=cash,peak=peak,peakAt=str(peakAt))
            n+=1
            daily[t.date()]=cash
            if k:busy=0
            if pnl>0:pfp+=pnl
            else:pfn-=pnl
        if not entry and not k:original+=float(core[i]['Pnl'])
    return dict(balance=cash,closedDD=dd*100,baskets=n,extraAccepted=accepted,profitFactor=pfp/pfn,open=len(openp),first60=first60,trough=troughAt,first1k=first1k,daily=daily)

from datetime import timedelta
def daily_log(d):
    a=min(d); b=max(d); cash=100.; out=[]
    while a<=b:
        new=d.get(a,cash)
        assert new>0
        out.append(np.log(new/cash))
        cash=new; a+=timedelta(days=1)
    return np.array(out)
def mc(ret,n,seed=291129,count=2000):
    rng=np.random.default_rng(seed)
    N=len(ret); theta=np.arange(n)
    ix=rng.integers(0,N-n+1,size=(count,(N+n-1)//n))
    curves=np.cumsum(ret[(ix[:,:,None]+theta[None,None,:]).reshape(count,-1)[:,:N]],axis=-1)
    dd=(1-np.exp((curves-np.maximum(np.maximum.accumulate(curves,axis=1),0)).min(axis=1)))*100
    return {'pct60':float((dd>=60).mean()*100),'meddd':float(np.median(dd))}
rows=[]
with zipfile.ZipFile(sys.argv[1]) as z:
 for c in [1,2]:
  j,e=load(z,c)
  for name,p,expected in P:
   a=run(j,e,c,p,1,1000)
   assert abs(a['balance']/expected[c-1]-1)<1e-8
   for lim in (125,250,1000):
    for f in (.4,.55,.7,.85,1,1.1,1.25):
     row=run(j,e,c,p,f,lim)
     d=row.pop('daily')
     if lim==1000 and ((name=='R9_GROWTH' and f in (1,1.1,1.25)) or (name=='R9_AGGRESSIVE' and f in (1,1.25))):
      ret=daily_log(d)
      row.update(MC20=mc(ret,20),MC60=mc(ret,60))
     rows.append(dict(profile=name,cost=c,limit=lim,factor=f,**row))
print(json.dumps({'scope':'2019-2026 fixed-ledger stress, closed DD only; one-time throttle or boost until first threshold','rows':rows},indent=2))
