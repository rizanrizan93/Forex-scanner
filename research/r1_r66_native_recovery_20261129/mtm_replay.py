"""Independent synchronized M1 OHLC replay; approximate recovered parameter vectors, not native C# or original R66."""
import json,time
from pathlib import Path
import numpy as np,pandas as pd
from numba import njit
from seed_combo import read_extended, START,SPLIT,MID,END,ln,outcomes
ROOT=Path(__file__).resolve().parent;N=END-START;MONTHS=179
SPECS=[(i,s,tf,l,ema,fam,reg,sl,tp,hold*tf) for i,(s,tf,l,ema,fam,reg,sl,tp,hold) in ln.M.items()]+[(101,0,5,16,0,'sell_break','all',.75,1.5,1440),(102,0,5,64,0,'buy_break','all',1.25,5.,1440),(103,0,5,64,0,'buy_break','all',1.25,7.5,1440),(104,0,5,64,0,'buy_break','all',1.75,10.5,4320),(110,1,60,10,50,'buy_break','all',1.,6.,2160),(111,0,240,10,300,'cross','all',2.,4.,17280),(100,2,240,10,300,'buy_break','all',1.25,8.,17280)]
IDS=np.array([r[0] for r in SPECS]);K=len(IDS)
def signals(d,s,cut):
 t=d.index.asi8//60000000000;o,h,l,c=[d[x].to_numpy() for x in ['open','high','low','close']];cache={};rows=[]
 base=np.full(len(t),.00018) if s==0 else np.maximum(d.spread.to_numpy(),.26)+.10 if s==1 else o*.0008
 for j,(mid,sym,tf,look,ema,fam,reg,sl,tp,hold) in enumerate(SPECS):
  if s!=sym:continue
  if tf not in cache:
   b=d.resample(f'{tf}min').agg({'open':'first','high':'max','low':'min','close':'last'}).dropna();ct=d.close.resample(f'{tf}min').count().reindex(b.index);at=b.index+pd.Timedelta(minutes=tf);tm=at.asi8//60000000000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);p=b.close.shift();atr=pd.concat([b.high-b.low,(b.high-p).abs(),(b.low-p).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();median=atr.shift().rolling(50).median();v=(ix<len(t))&(t[safe]==tm)&(ct.to_numpy()==tf)&(tm>=START)&(tm<cut)&(atr.to_numpy()>0);cache[tf]=b,at,ix,atr,median,v
  b,at,ix,atr,median,v=cache[tf];trend=b.close.ewm(span=max(ema,1),adjust=False).mean();top=b.high.shift().rolling(look).max();bot=b.low.shift().rolling(look).min();up=b.close>trend;down=b.close<trend
  if fam=='breakout':buy=(b.close>top)&up;sell=(b.close<bot)&down
  elif fam=='buy_break':buy=(b.close>top)&(up if ema else True);sell=np.zeros(len(b),bool)
  elif fam=='sell_break':sell=(b.close<bot)&(down if ema else True);buy=np.zeros(len(b),bool)
  elif fam=='pullback':buy=(b.low<trend)&up&(b.close>b.open);sell=(b.high>trend)&down&(b.close<b.open)
  elif fam=='cross':
   f=b.close.ewm(span=max(3,ema//4),adjust=False).mean();buy=(b.close>f)&(b.close.shift()<=f.shift())&up;sell=(b.close<f)&(b.close.shift()>=f.shift())&down
  else:
   buy=(b.low<bot)&(b.close>bot);sell=(b.high>top)&(b.close<top)
   if fam=='sweep':buy=buy&up;sell=sell&down
   else:buy=buy&down;sell=sell&up
  side=np.where(buy,1,np.where(sell,-1,0));good=v&(side!=0)&(np.arange(len(b))>=max(ema,look,80))
  if s!=2:good&=at.dayofweek<5
  if reg!='all':good&=(atr<=median if reg=='compression' else atr>median).to_numpy()
  k=np.flatnonzero(good);ind=ix[k];ss=side[k].astype(np.int64);aa=atr.to_numpy()[k];scores=[];counts=[]
  for co in [1,2]:
   e,pnl,lo,hi,st=outcomes(ind,ss,aa,sl,tp,hold,t,o,h,l,c,base*co);fund=o[ind]*[.00002,.00005,.0003][s]*co*(e-t[ind])/1440;r=np.clip((pnl-fund)/st,-5,10);order=np.argsort(e,kind='stable');ee=e[order];rr=r[order];cs=np.r_[0,np.cumsum(rr)];sq=np.r_[0,np.cumsum(rr*rr)];right=np.searchsorted(ee,t[ind],side='left');left=np.searchsorted(ee,t[ind]-180*1440,side='left');n=right-left;mean=(cs[right]-cs[left])/np.maximum(n,1);var=np.maximum(0,(sq[right]-sq[left])/np.maximum(n,1)-mean*mean);scores.append(mean-.5*np.sqrt(var/np.maximum(n,1)));counts.append(n)
  rows.append(np.column_stack([t[ind]-START,np.full(len(k),s),np.full(len(k),j),ss,aa*sl,aa*tp,np.full(len(k),hold),np.minimum(*scores),np.minimum(*counts)]))
 return np.concatenate(rows)
def prepare():
 p=ROOT/'mtm_cache';p.mkdir(exist_ok=True);pr=np.lib.format.open_memmap(p/'prices.npy',mode='w+',dtype='float64',shape=(3,5,N));pr[:]=np.nan;all_s=[];coverage={};checks=[]
 for s in range(3):
  d=read_extended(s);assert d.index.is_unique and d.index.is_monotonic_increasing;coverage[str(s)]=[len(d),str(d.index[0]),str(d.index[-1])];a=signals(d,s,END);all_s.append(a);print('SIGNALS',s,len(a),flush=True)
  cut=MID if s<2 else (pd.Timestamp('2023-01-01',tz='UTC').value//60000000000);prefix=signals(d[d.index<pd.Timestamp(cut,unit='m',tz='UTC')],s,cut);full=a[a[:,0]<cut-START];assert full.shape==prefix.shape and np.allclose(full,prefix,rtol=1e-7,atol=1e-8),(s,full.shape,prefix.shape);checks.append([s,len(prefix),True]);print('PREFIX PASS',s,len(prefix),flush=True)
  t=d.index.asi8//60000000000;g=(t>=START)&(t<END);ind=t[g]-START
  for k,name in enumerate(('open','high','low','close')):pr[s,k,ind]=d[name].to_numpy()[g]
  pr[s,4,ind]=.00018 if s==0 else np.maximum(d.spread.to_numpy()[g],.26)+.10 if s==1 else d.open.to_numpy()[g]*.0008
  del d;pr.flush()
 a=np.concatenate(all_s);a=a[np.lexsort((a[:,2],-a[:,7],a[:,0]))];np.save(p/'signals.npy',a);(p/'metadata.json').write_text(json.dumps(dict(coverage=coverage,prefix=checks,specs=SPECS,signals=len(a)),indent=2));print('PREPARED',len(a),flush=True)
@njit
def equity(cash,pos,marks,t,fund):
 eq=cash;mar=0.
 for s in range(3):
  q,ep,side,ent,st,tp,exp,fee,mid=pos[s]
  if q>0:eq+=q*(side*(marks[s]-ep)-ep*fund[s]*(t-ent)/1440);mar+=q*marks[s]/200
 return eq,mar
@njit
def close(s,t,px,cash,pos,fund,ledger,n,reason):
 q,ep,side,ent,st,tp,exp,fee,mid=pos[s];net=q*(side*(px-ep)-ep*fund[s]*(t-ent)/1440)-fee;cash+=net+fee;ledger[n]=np.array([ent,t,s,mid,net,cash,reason,q,ep,px]);pos[s,0]=0;return cash,n+1
@njit
def replay(pr,a,mask,risk,guard,adaptive,limit,co,start,end,seed):
 cash=100.;peak=100.;dd=0.;minimum=100.;maxmargin=0.;maxentry=0.;maxrisk=0.;pos=np.zeros((3,9));marks=np.zeros(3);fund=np.array([.00002,.00005,.0003])*co;caps=np.array([2e6,2000.,100.]);step=np.array([1000.,1.,.01]);ledger=np.zeros((len(a)+3,10));n=0;stopouts=0;reject=0;overlap=0;markcount=0;active=0;i=np.searchsorted(a[:,0],start);t=start;graduated=not seed
 while t<end:
  if active==0:
   if i>=len(a) or a[i,0]>=end:break
   t=max(t,int(a[i,0]))
  for s in range(3):
   op=pr[s,0,t]
   if np.isnan(op):continue
   marks[s]=op;q,ep,side,ent,st,tp,exp,fee,mid=pos[s]
   if q>0:
    if side*(op-st)<=0:cash,n=close(s,t,op,cash,pos,fund,ledger,n,1);active-=1
    elif side*(op-tp)>=0:cash,n=close(s,t,tp,cash,pos,fund,ledger,n,2);active-=1
    elif t>=exp:cash,n=close(s,t,op,cash,pos,fund,ledger,n,3);active-=1
  eq,mar=equity(cash,pos,marks,t,fund);peak=max(peak,eq);dd=max(dd,1-eq/peak);minimum=min(minimum,eq);markcount+=1
  if eq>0:maxmargin=max(maxmargin,mar/eq)
  if seed and (cash>=125 or t-start>=90*1440):graduated=True
  while i<len(a) and a[i,0]==t:
   row=a[i];i+=1;s=int(row[1]);j=int(row[2]);op=pr[s,0,t]
   if not mask[j] or pos[s,0]>0 or active>=limit or np.isnan(op) or eq<=0:continue
   if not graduated and not (101<=IDS[j]<=104):continue
   if adaptive and (row[8]<8 or row[7]<0):continue
   dr=1-eq/peak;rr=risk
   if guard and dr>.20:rr*=.6 if dr<.3 else (.3 if dr<.4 else .1)
   if dr>=.58:continue
   planned=0.
   for k in range(3):
    if pos[k,0]>0:planned+=pos[k,0]*abs(pos[k,1]-pos[k,4])+pos[k,7]
   fee=pr[s,4,t]*co;per=row[4]+fee
   q=np.floor(min(eq*rr/(per+rr*fee),max(0.,eq*.05-planned)/(per+.05*fee),max(0.,eq*.5-mar)/(op/200+.5*fee),caps[s])/step[s])*step[s]
   if q<step[s]:reject+=1;continue
   pos[s]=np.array([q,op,row[3],t,op-row[3]*row[4],op+row[3]*row[5],t+row[6],q*fee,j]);cash-=q*fee;overlap+=active>0;active+=1
   eq,mar=equity(cash,pos,marks,t,fund);peak=max(peak,eq);dd=max(dd,1-eq/peak);minimum=min(minimum,eq);markcount+=1
   if eq>0:maxentry=max(maxentry,mar/eq);maxrisk=max(maxrisk,(planned+q*per)/eq)
  for ph in range(3):
   for s in range(3):
    q,ep,side,ent,st,tp,exp,fee,mid=pos[s]
    if q<=0 or np.isnan(pr[s,0,t]):continue
    if ph==0:marks[s]=max(pr[s,2,t],st) if side>0 else min(pr[s,1,t],st)
    elif ph==1:marks[s]=min(pr[s,1,t],tp) if side>0 else max(pr[s,2,t],tp)
    else:marks[s]=pr[s,3,t]
   eq,mar=equity(cash,pos,marks,t,fund);peak=max(peak,eq);dd=max(dd,1-eq/peak);minimum=min(minimum,eq);markcount+=1
   if eq>0:maxmargin=max(maxmargin,mar/eq)
   if active>0 and eq<=.5*mar:
    stopouts+=1
    for s in range(3):
     if pos[s,0]>0:cash,n=close(s,t,marks[s],cash,pos,fund,ledger,n,4)
    active=0
   else:
    for s in range(3):
     q,ep,side,ent,st,tp,exp,fee,mid=pos[s]
     if q<=0 or np.isnan(pr[s,0,t]):continue
     if ph==0 and ((side>0 and pr[s,2,t]<=st) or (side<0 and pr[s,1,t]>=st)):cash,n=close(s,t,st,cash,pos,fund,ledger,n,1);active-=1
     elif ph==1 and ((side>0 and pr[s,1,t]>=tp) or (side<0 and pr[s,2,t]<=tp)):cash,n=close(s,t,tp,cash,pos,fund,ledger,n,2);active-=1
   if active==0:break
  if cash<=0 and active==0:break
  t+=1
 for s in range(3):
  if pos[s,0]>0:cash,n=close(s,min(t,end-1),marks[s],cash,pos,fund,ledger,n,5)
 dd=max(dd,1-cash/peak);minimum=min(minimum,cash)
 return cash,100*dd,minimum,100*maxmargin,100*maxentry,100*maxrisk,stopouts,reject,overlap,markcount,ledger[:n]
def pack(x,b,e):
 l=x[-1];p=l[:,4];dates=pd.to_datetime(l[:,0].astype('int64')+START,unit='m',utc=True);mo=(dates.year.to_numpy()-2012)*12+dates.month.to_numpy()-1;months=np.bincount(mo,minlength=MONTHS) if len(l) else np.zeros(MONTHS,int);a0=pd.Timestamp(START+b,unit='m',tz='UTC');a1=pd.Timestamp(START+e-1,unit='m',tz='UTC');num=(a1.year-a0.year)*12+a1.month-a0.month+1
 return dict(balance=float(x[0]),floating_m1_model_dd_pct=float(x[1]),min_equity=float(x[2]),max_mark_margin_pct=float(x[3]),max_entry_margin_pct=float(x[4]),max_entry_planned_risk_pct=float(x[5]),stopouts=int(x[6]),rejected_size=int(x[7]),overlap=int(x[8]),equity_marks=int(x[9]),baskets=len(l),baskets_per_month=len(l)/num,monthly=months.tolist(),symbols=np.bincount(l[:,2].astype(int),minlength=3).tolist(),cash_residual=float(x[0]-100-p.sum()),pf=float(p[p>0].sum()/(-p[p<0].sum())) if (p<0).any() else None)
def main():
 p=ROOT/'mtm_cache'
 if not (p/'metadata.json').exists():prepare()
 pr=np.load(p/'prices.npy',mmap_mode='r');a=np.load(p/'signals.npy');meta=json.loads((p/'metadata.json').read_text());sets={'all':IDS.tolist(),'stable':[25,26,100],'lineage':ln.IDS+[100],'seed_addon':[101,102,103,104,110,111,100],'mix':[3,25,26,50,51,53,55,57,58,59,100,101,102,103,104,110,111]};configs=[]
 for name,mods in sets.items():
  for risk in [.015,.03,.05]:
   for adaptive in [False,True]:
    for limit in [1,3]:configs.append(dict(name=name,mods=mods,risk=risk,guard=True,adaptive=adaptive,limit=limit,seed=False))
 for risk in [.025,.05]:
  for limit in [1,3]:
   for guard in [False,True]:configs.append(dict(name='all_seed_expiry',mods=IDS.tolist(),risk=risk,guard=guard,adaptive=False,limit=limit,seed=True))
 def run(c,b,e,co):return replay(pr,a,np.isin(IDS,c['mods']),c['risk'],c['guard'],c['adaptive'],c['limit'],float(co),b,e,c['seed'])
 ranked=[];st=time.monotonic()
 for j,c in enumerate(configs):
  r=[pack(run(c,0,SPLIT-START,co),0,SPLIT-START) for co in [1,2]];ok=all(x['floating_m1_model_dd_pct']<60 and x['stopouts']==0 and abs(x['cash_residual'])<.01 for x in r);score=min(x['balance'] for x in r) if ok else -1.;ranked.append((score,c,r));print('TRAIN',j,round(score,2),round(time.monotonic()-st,1),flush=True)
 ranked.sort(key=lambda x:x[0],reverse=True);(ROOT/'mtm_training.json').write_text(json.dumps(dict(metadata=meta,ranking=ranked),indent=2));final=[]
 for j,(score,c,tr) in enumerate(ranked[:12]):
  row=dict(rank=j+1,config=c,train=tr)
  for label,b,e in [('holdout_2016_2018',SPLIT-START,MID-START),('continuous',0,N)]:
   vals=[]
   for co in [1,2]:
    x=run(c,b,e,co);vals.append(pack(x,b,e))
    if label=='continuous':np.save(ROOT/f'mtm_ledger_{j+1}_cost{co}.npy',x[-1])
   row[label]=vals
  final.append(row);print('FINAL',j+1,[(round(x['balance'],2),round(x['floating_m1_model_dd_pct'],2),x['baskets']) for x in row['continuous']],flush=True);(ROOT/'mtm_results.json').write_text(json.dumps(dict(status='M1_MARK_TO_MARKET_NOT_NATIVE',metadata=meta,train_configs=len(configs),costs=[1,2],finalists=final,method='M1 adverse-first simultaneous OHLC synthetic path, gap stops, one wallet, 1:200, fixed caps, 5% planned risk 50% admission margin, fee upfront, modeled funding, stopout, prior-settled 180-day shadow scores; no ticks/native; reused historical windows not independent OOS.'),indent=2))
if __name__=='__main__':main()
