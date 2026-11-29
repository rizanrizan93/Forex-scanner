import os
import pandas as pd,numpy as np,zipfile,io,sys,json,math,hashlib
from pathlib import Path
D=Path(os.environ.get('RIZAN_RAW_DIR','./raw')); O=Path(os.environ.get('RIZAN_OUT_DIR','.')); AGG=dict(open='first',high='max',low='min',close='last')
P={'XAUUSD':('1h',10,50,1,1,6,36,.00012,.00005,1,100000),'EURUSD':('4h',10,300,0,2,4,72,.000055,.00002,1000,10000000),'BTCUSD':('4h',10,300,1,1.25,8,72,.0004,.0003,.01,3200)}
def agg(f):
 f=f.set_index('timestamp').sort_index();return f[~f.index.duplicated()].resample('30min').agg(AGG).dropna()
def load(s):
 if s=='BTCUSD':return agg(pd.read_csv(Path(os.environ.get('RIZAN_OUT_DIR','.'))/'BTCUSD_M1.csv.gz',parse_dates=['timestamp']))
 a=[]
 with zipfile.ZipFile(D/'RIZAN_XAU_EUR_KETAHANAN_2012_2026_FAIL.zip') as z:
  for n in z.namelist():
   if f'DAT_ASCII_{s}_M1_' not in n:continue
   with zipfile.ZipFile(io.BytesIO(z.read(n))) as zz:
    f=pd.read_csv(zz.open(next(k for k in zz.namelist() if k.endswith('.csv'))),sep=';',header=None,names=['timestamp','open','high','low','close','volume']);f.timestamp=pd.to_datetime(f.timestamp,format='%Y%m%d %H%M%S')+pd.Timedelta(hours=5);a.append(agg(f))
 if s=='XAUUSD':
  with zipfile.ZipFile(D/'RAW_XAU_EUR_REPLAY_EVIDENCE.zip') as z:
   for n in sorted(z.namelist()):
    if '/data/xau-' in n and n.endswith('.csv'):
     f=pd.read_csv(z.open(n));f.timestamp=pd.to_datetime(f.timestamp,utc=True).dt.tz_localize(None);a.append(agg(f))
 f=pd.concat(a).sort_index();return f[~f.index.duplicated(keep='last')]
def tape(s,m):
 tf,L,ema,side,sl,tp,hold,*_=P[s];b=m.resample(tf).agg(AGG).dropna();cl=b.close;pr=cl.shift();atr=pd.concat([b.high-b.low,(b.high-pr).abs(),(b.low-pr).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();tr=cl.ewm(span=ema,adjust=False).mean();fast=cl.ewm(span=max(3,ema//4),adjust=False).mean()
 if side: sig=np.where((cl>b.high.shift().rolling(L).max())&(cl>tr),1,0)
 else:sig=np.where((cl>fast)&(pr<=fast.shift())&(cl>tr),1,np.where((cl<fast)&(pr>=fast.shift())&(cl<tr),-1,0))
 sig[:301]=0; t=m.index.asi8; bt=b.index.asi8; dur=pd.Timedelta(tf).value; half=pd.Timedelta('30min').value; arr=m.to_numpy();out=[]
 for i in np.flatnonzero(sig):
  ent=bt[i]+dur
  if not pd.Timestamp('2012').value<=ent<pd.Timestamp('2026-04-01').value:continue
  j=np.searchsorted(t,ent)
  if j==len(t) or t[j]!=ent:continue
  d=int(sig[i]);e=arr[j,0];risk=atr.iloc[i]*sl
  if not np.isfinite(risk) or risk<=0:continue
  stop=e-d*risk;target=e+d*risk*tp/sl;k=j;px=None;reason='timeout'
  while k<len(t) and t[k]<ent+dur*hold:
   o,h,l,c=arr[k]
   if k>j and t[k]-t[k-1]>half:px=o;reason='gap';break
   if (d==1 and l<=stop) or (d==-1 and h>=stop):px=min(o,stop) if d==1 else max(o,stop);reason='stop';break
   if (d==1 and h>=target) or (d==-1 and l<=target):px=target;reason='target';break
   k+=1
  if px is None:
   if k>=len(t):continue
   px=arr[k,0]
  ex=t[k]+(half if reason in ('stop','target') else 0);out.append([pd.Timestamp(ent),pd.Timestamp(ex),d,e,stop,px,reason,d*(px-e),(ex-ent)/864e11,risk])
 return pd.DataFrame(out,columns=['entry','exit','side','entry_px','stop','exit_px','reason','gross','days','risk'])
def sim(s,t,c):
 *_,fee,fund,step,cap=P[s];cash=peak=100.;dd=0;n=0;gp=gn=0.;busy=pd.Timestamp('1900')
 for r in t.itertuples():
  if r.entry<busy or cash<=0:continue
  qty=math.floor(min(cash*.01/(r.risk+c*2*fee*r.entry_px),cash*.1*200/r.entry_px,cap)/step)*step
  if qty<step:continue
  pnl=(r.gross-c*(fee*(r.entry_px+r.exit_px)+fund*r.entry_px*r.days))*qty;cash+=pnl;peak=max(peak,cash);dd=max(dd,1-cash/peak);n+=1;busy=r.exit;gp+=max(pnl,0);gn+=max(-pnl,0)
 return dict(balance=cash,closedDD=dd*100,trades=n,PF=gp/gn if gn else None)
res={}
for s in P:
 m=load(s);x=tape(s,m);x.to_csv(O/f'{s}_tape.csv',index=False);res[s]={'first':str(m.index.min()),'last':str(m.index.max()),'bars':len(m),'signals':len(x),'tests':{}}
 for c in [1,2]:
  for k,sub in [('pre2019',x[x.entry<pd.Timestamp('2019')]),('2019plus',x[x.entry>=pd.Timestamp('2019')])]:
   if len(sub):res[s]['tests'][f'{k}_cost{c}']=sim(s,sub,c)
 print(s,res[s],flush=True);(O/'results.json').write_text(json.dumps(res,indent=2))
