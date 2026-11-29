"""Conditional 2019–2026 fixed-ledger experiment only; never a continuous R66 replay."""
import argparse,csv,gzip,hashlib,io,json,math,zipfile
from pathlib import Path
from datetime import datetime,date,timedelta
import numpy as np
R9={'R9_DEFENSIVE':[.7502,1.5,1.5,1.3,1.1313,.9853,.4,.4821,.025,.4571],'R9_BALANCED':[.8,1.25,1.5,1.3,1.2,1.1,.4,.8,.02,.5],'R9_GROWTH':[.827,1.5,1.5,1.3,1.1863,1,.4518,.7168,.025,.41],'R9_AGGRESSIVE':[.9,1.5,1.5,1.3,1.1,1.1,.4,.6,.02,.4]}
R28=[.6676461,1.995,1.575,.988,.88545058875,1.0401,.504,.6,.0263925,.19475,.0475,.002671875,.044923828125,500,1.25,1.9828875,1.782,2.338875,1.4625,.49725,1.53,1.37548125,.726,.36196875,.5775,.02,.15,2,.710125,1,1.365,.8]
R21=[.8160119,2.1945,1.65375,.988,1.068417,1.0401,.504,.51,.030351375,.2,.0475,.00296875,.0515302734375,1000,1.1875,1.5069945,1.458,1.9552995,1.4625,.4723875,1.71,1.4812875,.5808,.2413125,.385,.02255,.1425,2,.65,1,1.3,1]
EXPECTED='c82e2d7688461669dc6ff2932ab3b1022e3ce7e33d2a2a8ea52aa417f8ffc01f'
def utc(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def load(z,c):
 l=json.loads(gzip.decompress(z.read(f'replay_source/inputs/P3_BUY050_B_cost{c}.json.gz')))['Ledger'];x=list(csv.DictReader(io.StringIO(z.read(f'BTC_extra_269_baskets_cost{c}.csv').decode('utf-8-sig'))));ev=sorted((utc(r[k]),int(k=='Entry'),0,i) for i,r in enumerate(l) for k in ('Entry','Exit'));cash=100.;ref={};ret={}
 for t,e,k,i in ev:
  if e:ref[i]=cash
  else:ret[i]=float(l[i]['Pnl'])/ref[i];cash+=float(l[i]['Pnl'])
 ev.extend((utc(r[k]),int(k=='entry_utc'),1,i) for i,r in enumerate(x) for k in ('entry_utc','exit_utc'))
 return sorted(ev),l,x,ret

def run(inp,p,c,seed,guard=None,scale=1.,initial_draw=0.):
 ev,l,x,ret=inp;cash=seed;peak=seed/(1-initial_draw);dd=initial_draw;op={};busy=False;daily={};annual={};n=extra=0
 for t,e,k,i in ev:
  if e:
   if cash<=0:break
   draw=1-cash/peak;f=scale
   if len(p)>10:
    f*=(max(p[28],1-p[27]*(draw-p[26])) if draw>p[26] else 1)*p[29]**min(len(op),3)*(p[30] if cash>=1000 else p[31])
    if cash<1000:f*=p[22]*(p[24] if draw>=p[23] else 1)
   if guard:
    t1,t2,g1,g2=guard;f*=1 if draw<t1 else g1 if draw<t2 else g2
   if not k:
    phase=p[3] if cash<1000 else p[4] if cash<100000 else p[5];op[k,i]=ret[i]*cash*phase*p[{'XAUUSD':0,'EURUSD':1,'BTCUSD':2}[l[i]['Symbol']]]*(p[7] if draw>=p[6] else 1)*f
   elif not busy and draw<p[9]:
    r=x[i];px=float(r['entry_px']);stop=float(r['stop_px']);fee=abs(px-stop)+px*(.0005+.0012*c);q=math.floor(min(cash*p[8]*f/fee,cash*.1*200/px,3200)*100)/100
    if q>=.01:op[k,i]=float(r['pnl_usd'])/float(r['btc_qty'])*q;busy=True;extra+=1
  elif (k,i) in op:
   cash+=op.pop((k,i));peak=max(peak,cash);dd=max(dd,1-cash/peak);annual[str(t.year)]=cash;daily[t.date().isoformat()]=cash;n+=1
   if k:busy=False
 if op:raise ValueError('unclosed positions or insolvency')
 return dict(balance=cash,closedDD=100*dd,baskets=n,extraAccepted=extra,annual=annual),daily

def mc(daily,seed,block,random_seed):
 a=[];prev=seed;start=date(2019,1,1);end=date(2026,10,9)
 for i in range((end-start).days+1):
  v=daily.get((start+timedelta(days=i)).isoformat(),prev)
  if v<=0:return None
  a.append(math.log(v/prev));prev=v
 a=np.array(a);n=len(a);rng=np.random.default_rng(random_seed);ends=[];dds=[]
 for i in range(1000):
  idx=(rng.integers(0,n,size=(math.ceil(n/block),1))+np.arange(block))%n;seq=np.cumsum(a[idx].ravel()[:n]);high=np.maximum.accumulate(np.r_[0,seq])[1:];ends.append(seed*np.exp(seq[-1]));dds.append(100*(1-np.exp(np.min(seq-high))))
 return dict(paths=1000,block=block,balanceP05P50P95=np.percentile(ends,[5,50,95]).tolist(),closedDDP05P50P95=np.percentile(dds,[5,50,95]).tolist(),ddAtLeast60Pct=float(np.mean(np.array(dds)>=60)*100))
def main():
 p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();assert hashlib.sha256(a.archive.read_bytes()).hexdigest()==EXPECTED
 profiles={**R9,'R28_PARTIAL':R28,'R21_PARTIAL':R21};seed=1864411.39;rows=[];controls=[];screen=[]
 with zipfile.ZipFile(a.archive) as z:
  inputs={c:load(z,c) for c in (1,2)}
 for c,inp in inputs.items():
  for name,p in R9.items():
   r,_=run(inp,p,c,100.);controls.append(dict(profile=name,cost=c,**r))
 for name,p in profiles.items():
  for c,inp in inputs.items():
   for draw in (0.,.2,.4):
    r,d=run(inp,p,c,seed,initial_draw=draw);item=dict(profile=name,cost=c,seedUSD=seed,assumedHandoffDraw=draw,**r)
    if draw==0:item['mc']=[mc(d,seed,b,291600+b) for b in (20,60)]
    rows.append(item)
 # Explicit sensitivity, no original R28 claims, selection by both cost historical DD and worst balance.
 for name,p in profiles.items():
  for scale in (.5,.65,.8,1.):
   for guard in ((.15,.30,.65,.3),(.20,.35,.65,.3),(.25,.4,.75,.4)):
    results=[run(inputs[c],p,c,seed,guard,scale)[0] for c in (1,2)]
    screen.append(dict(profile=name,scale=scale,guard=guard,results=results))
 eligible=sorted([x for x in screen if all(r['closedDD']<60 for r in x['results'])],key=lambda x:min(r['balance'] for r in x['results']),reverse=True)
 for x in eligible[:6]:
  x['mc']=[[mc(run(inputs[c],profiles[x['profile']],c,seed,x['guard'],x['scale'])[1],seed,b,291600+b) for b in (20,60)] for c in (1,2)]
 out=dict(status='CONDITIONAL_HANDOFF_ONLY_NOT_R66_REPLAY_NOT_NATIVE',archiveSHA256=EXPECTED,scope='2019–2026-10-09 only',assumedSeedUSD=seed,seedSource='Unverified historical R66 report; not generated in this test',earlyReplayExecuted=False,nativeReplayExecuted=False,floatingDD=None,controls=controls,baseCases=rows,screen=screen,eligibleCount=len(eligible),topRobust=eligible[:6],limitations=['No R66 source or ledger; no continuous 2012–2026 result. Handoff seed equal across cost cases, unknown early cost2. Peak scenarios assumed.','Fixed incumbent PnL rescaling ignores broker limits/margin/stop-out, actual floating DD and market impact. R28/R21 omit indices 10–21,25 and missing tapes.','MC resamples realized daily log returns only, 1000 paths per block, not order replay. Guard screening in sample.'],liveChange=False)
 a.out.write_text(json.dumps(out,indent=2));print('CONTROLS',[(x['profile'],x['cost'],round(x['balance'],2)) for x in controls]);print('BASE',[(x['profile'],x['cost'],round(x['balance'],2),round(x['closedDD'],2),[m['ddAtLeast60Pct'] for m in x['mc']]) for x in rows if x['assumedHandoffDraw']==0]);print('ROBUST',[(x['profile'],x['scale'],x['guard'],[(round(r['balance'],2),round(r['closedDD'],2)) for r in x['results']],[[m['ddAtLeast60Pct'] for m in y] for y in x['mc']]) for x in eligible[:6]]);print('ELIGIBLE',len(eligible),'SCREEN',len(screen))
if __name__=='__main__':main()
