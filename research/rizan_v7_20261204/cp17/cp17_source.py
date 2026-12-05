"""Reconstruct SOURCE15 raw signal candidates; compare exact checkpoint bytes before financial use."""
import numpy as np,pandas as pd,itertools,json,hashlib,gzip,sys
from pathlib import Path
P=Path(__file__).resolve().parent; sys.path.insert(0,str(P/'legacy/freeze10512'))
from signal_generators import generate as opengenerate,gen as crossgenerate
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]); START=int(pd.Timestamp('2012-01-01',tz='UTC').value//60_000_000_000); MID=int(pd.Timestamp('2019-01-01',tz='UTC').value//60_000_000_000); END=int(pd.Timestamp('2026-11-13T03:00:00Z').value//60_000_000_000)
sha=lambda b:hashlib.sha256(b).hexdigest()
def agg(m,tf):
 g=m.resample(f'{tf}min').agg({'open':'first','high':'max','low':'min','close':'last'});g['count']=m.close.resample(f'{tf}min').count();g=g.dropna();pc=g.close.shift().fillna(g.open);g['atr']=pd.concat([g.high-g.low,(g.high-pc).abs(),(g.low-pc).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False).mean();return g

def family1(d,cut):
 t=d.index.asi8//60_000_000_000;ht={}
 for tf in [60,240]:
  b=agg(d,tf);b['trend']=np.sign(b.close.ewm(span=20,adjust=False).mean()-b.close.ewm(span=80,adjust=False).mean());b.index+=pd.Timedelta(minutes=tf);ht[tf]=b[['trend','count']]
 parts=[]
 for tf,look,comp,lim in [(60,16,.85,.5),(30,8,.65,.65)]:
  h=agg(d,tf);a=h.atr;at=h.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);common=(h['count'].to_numpy()==tf)&(tm>=START)&(tm<cut)&(at.dayofweek<5)&(at.hour>=6)&(at.hour<17)&(ix<len(t))&(t[safe]==tm)&np.isfinite(a)&(a>0)&(np.arange(len(h))>=100);trend={}
  for q in [60,240]:
   b=ht[q];j=b.index.get_indexer(at,method='pad');k=np.maximum(j,0);age=(at.asi8-b.index.asi8[k])/60e9;trend[q]=np.where((j>=0)&(age>=0)&(age<=2*q)&(b['count'].to_numpy()[k]==q),b.trend.to_numpy()[k],0)
  body=h.close-h.open;vol=a.shift().rolling(60,min_periods=50).median();top=h.high.shift().rolling(look).max();bot=h.low.shift().rolling(look).min();pp=[]
  for side,test in [(1,(h.close>top+.05*a)&(body>lim*a)&(a.shift()<comp*vol)),(-1,(h.close<bot-.05*a)&(body<-lim*a)&(a.shift()<comp*vol))]:
   eligible=((trend[60]==side)|(trend[240]==side)) if tf==60 else (trend[240]==side);q=np.flatnonzero(common&test.to_numpy()&eligible);r=np.zeros(len(q),DT);r['t']=tm[q];r['symbol']=1;r['side']=side;r['trend']=1+2*(trend[60][q]==side)+4*(trend[240][q]==side);r['atr']=a.to_numpy()[q];r['anchor']=(h.low-.03*a if side==1 else h.high+.03*a).to_numpy()[q];pp.append(r)
  pp=np.concatenate(pp);pp=pp[np.argsort(pp['t'],kind='stable')];parts.append(pp)
 q=np.concatenate(parts);q=q[np.argsort(q['t'],kind='stable')];q=q[np.r_[True,q['t'][1:]!=q['t'][:-1]]];s=q[q['side']==-1].copy();s['trend']=257;return s

def raw_legacy(d,cut,keys):
 t=d.index.asi8//60_000_000_000;out={};h4=agg(d,240);h4['strength']=(h4.close.ewm(span=20,adjust=False).mean()-h4.close.ewm(span=80,adjust=False).mean())/h4.atr;h4['vol']=h4.atr/h4.atr.shift().rolling(60,min_periods=40).median();h4.index+=pd.Timedelta(hours=4)
 for tf in sorted({k[0] for k in keys}):
  h=agg(d,tf);a=h.atr;at=h.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);j=h4.index.get_indexer(at,method='pad');k=np.maximum(j,0);age=(at.asi8-h4.index.asi8[k])/60e9;st=h4.strength.to_numpy()[k];vol=h4.vol.to_numpy()[k];low=tf==10;common=(h['count'].to_numpy()==tf)&(tm>=START)&(tm<cut)&(at.dayofweek<5)&(at.hour>=(7 if low else 6))&(at.hour<(16 if low else 18))&(ix<len(t))&(t[safe]==tm)&(j>=80)&(age>=0)&(age<=480)&(h4['count'].to_numpy()[k]==240)&np.isfinite(st)&np.isfinite(vol)&(np.arange(len(h))>=160)&(a.to_numpy()>0);body=h.close-h.open;cp=(h.close-h.low)/(h.high-h.low).replace(0,np.nan);av=a.shift().rolling(60,min_periods=50).median()
  for key in [k for k in keys if k[0]==tf]:
   _,side,lb,comp,lim,fam,mode=key;top=h.high.shift().rolling(lb).max();bot=h.low.shift().rolling(lb).min();boundary=top if side==1 else bot;breakout=(side*(h.close-boundary)>.05*a)&(side*body>lim*a)&(a.shift()<comp*av);sweep=((h.low<bot)&(h.close>bot)&(cp>.7) if side==1 else (h.high>top)&(h.close<top)&(cp<.3))&(side*body>0);prior=boundary.where(breakout).shift().ffill(limit=3);retest=((h.low<=prior+.15*a) if side==1 else (h.high>=prior-.15*a))&(side*(h.close-prior)>.05*a)&(side*body>0)
   if not low:retest&=((cp>.6) if side==1 else (cp<.4))
   test={'break':breakout,'retest':retest,'sweep':sweep}[fam];gate=(side*st>.7)&(vol<1.7) if mode=='trend' else (abs(st)<.7)&(vol<1.4);q=np.flatnonzero(common&gate&test.to_numpy());anchor=(h.low-.03*a if side==1 else h.high+.03*a).to_numpy()[q];out[key]=np.column_stack([ix[q],np.full(len(q),side),a.to_numpy()[q],anchor])
 return out

def asia9(d,cut):
 t=d.index.asi8//60_000_000_000;h4=agg(d,240);h4['strength']=(h4.close.ewm(span=20,adjust=False).mean()-h4.close.ewm(span=80,adjust=False).mean())/h4.atr;h4.index+=pd.Timedelta(hours=4)
 asia=d[d.index.hour<6].groupby(d[d.index.hour<6].index.normalize()).agg(high=('high','max'),low=('low','min'),count=('close','size'));asia=asia[asia['count']>=300];asia.index+=pd.Timedelta(hours=6)
 tf=15;b=agg(d,tf);at=b.index+pd.Timedelta(minutes=tf);tm=at.asi8//60_000_000_000;ix=np.searchsorted(t,tm);safe=np.minimum(ix,len(t)-1);j=h4.index.get_indexer(at,method='pad');jj=np.maximum(j,0);st=h4.strength.to_numpy()[jj];age=(at.asi8-h4.index.asi8[jj])/60e9;a=b.atr;body=b.close-b.open;cp=(b.close-b.low)/(b.high-b.low).replace(0,np.nan)
 common=(b['count'].to_numpy()==tf)&(tm>=START)&(tm<cut)&(at.dayofweek<5)&(at.hour>=7)&(at.hour<17)&(ix<len(t))&(t[safe]==tm)&(j>=80)&(age<=480)&(a.to_numpy()>0)&(h4['count'].to_numpy()[jj]==240)&np.isfinite(st)
 k=asia.index.get_indexer(at,method='pad');z=np.maximum(k,0);ra=(at.asi8-asia.index.asi8[z])/60e9;valid=(k>=0)&(ra<=11*60)&(at.normalize()==asia.index[z].normalize());edge=pd.Series(asia.high.to_numpy()[z],index=b.index);br=(b.close-edge>.05*a)&(b.close.shift()-edge<=0)&(body>.4*a)&(cp>.65);prior=edge.where(br).shift().ffill(limit=3);retest=(b.low-prior<.15*a)&(b.close-prior>.02*a)&(body>.1*a)&(cp>.6)&(prior==edge);q=np.flatnonzero(common&valid&(abs(st)<.9)&retest.to_numpy());return np.column_stack([ix[q],np.ones(len(q)),a.to_numpy()[q],(b.low-.05*a).to_numpy()[q]])

def pack(d,v,sid,mod,filtered=True):
 t=d.index.asi8//60_000_000_000;i=v[:,0].astype('int64');side=v[:,1];atr=v[:,2];anchor=v[:,3];valid=np.ones(len(v),bool)
 if filtered:
  # original proxy tape excludes crossed anchors and insufficient friction-adjusted target R
  o=d.open.to_numpy()[i];sp=d.spread.to_numpy()[i] if sid else np.full(len(i),.00001);valid=side*(o-anchor)>0
  tp=5. if mod==7 else 8.;hold=240 if mod==7 else 480
  for co in (1,2):
   slip=(.00001 if sid==0 else .05)*co;fee=(.00003 if sid==0 else .03)*co;entry=o+np.where(side>0,sp,0)+side*slip;an=anchor+np.where(side<0,sp,0);dist=np.maximum.reduce([1.25*atr,side*(entry-an),np.full(len(i),.00005 if sid==0 else .5)]);fund=(.00002 if sid==0 else .00005)*co;per=dist+2*fee+slip+entry*fund*hold/1440;valid&=(tp*dist-2*fee-slip)/per>=.8
 q=np.zeros(valid.sum(),DT);q['t']=t[i[valid]];q['symbol']=sid;q['side']=side[valid];q['atr']=atr[valid];q['anchor']=anchor[valid];q['trend']=1+(mod<<8);return q

KEYS={2:(60,1,8,0,0,'sweep','trend'),3:(120,1,32,.85,.35,'break','trend'),4:(30,-1,32,.85,.35,'retest','trend'),6:(10,1,12,.85,.65,'sweep','range'),7:(10,-1,12,.85,.65,'sweep','range'),8:(10,-1,12,.85,.65,'sweep','trend')}
def main():
 D=P/'november_research/data/corrected'; out=P/'cp17_source';out.mkdir(exist_ok=True);lock=json.loads((P/'legacy/freeze10512/FREEZE_LOCK.json').read_text());ds=[]
 for sid,name in enumerate(['eur','xau']):
  cols=['timestamp','open','high','low','close']+(['spread'] if sid else []); d=pd.read_csv(D/f'{name}_2012_2026.csv',usecols=cols,parse_dates=['timestamp'],date_format='ISO8601').set_index('timestamp');assert d.index.is_unique and d.index.is_monotonic_increasing;ds.append(d)
 expected={0:(5193,'ab539d07c2fcf38c41fffbed61850bbed838fdf99b4d3e4c62ddc234fcf19291'),1:(4150,'a238f2ffbfcf28cd534e2ee385c2decb9293fe9ffabeb1d932fb83d9ba741207')};report={}
 for sid in (0,1):
  d=ds[sid];old=np.frombuffer(gzip.decompress((P/'legacy/native_seed'/f'base8400_symbol{sid}.bin.gz').read_bytes()),DT);parts=[];meta={}
  ids=[m for m in KEYS if np.any((old['trend']>>8)==m)];raw=raw_legacy(d,END,[KEYS[m] for m in ids]);pre_d=d[d.index<pd.Timestamp('2019-01-01',tz='UTC')].copy();pre=raw_legacy(pre_d,MID,[KEYS[m] for m in ids]);
  if sid==0:raw9=asia9(d,END);pre9=asia9(pre_d,MID)
  for m in ([1] if sid==1 else [])+ids+([9] if sid==0 else []):
   qold=old[(old['trend']>>8)==m];variants=[]
   for filtered in ([True] if m==1 else [False,True]):
    q=family1(d,END) if m==1 else pack(d,raw9 if m==9 else raw[KEYS[m]],sid,m,filtered);pr=family1(pre_d,MID) if m==1 else pack(pre_d,pre9 if m==9 else pre[KEYS[m]],sid,m,filtered);assert q[q['t']<MID].tobytes()==pr.tobytes(),(sid,m,filtered);match=len(set(pr.tobytes()[i:i+40] for i in range(0,len(pr)*40,40))&set(qold.tobytes()[i:i+40] for i in range(0,len(qold)*40,40)));variants.append((q,dict(filtered=filtered,n=len(q),pre=len(pr),archived=len(qold),matched=match,sha=sha(q.tobytes()),prefix_sha=sha(pr.tobytes()))))
   meta[str(m)]=[v[1] for v in variants];print('FAMILY',sid,m,meta[str(m)],flush=True);parts.append(variants)
  op=opengenerate(d,sid,END);cr=crossgenerate(d,ds[1-sid],sid,END)
  for mod,desc in lock['extra'].items():
   if desc['symbol']!=sid:continue
   x=(op if desc['kind']=='open' else cr)[tuple(desc['key'])];q=np.zeros(len(x),DT);q['t']=x[:,0];q['symbol']=sid;q['side']=x[:,2];q['trend']=1+(int(mod)<<8);q['atr']=x[:,3];q['anchor']=x[:,4];assert sha(q[q['t']<MID].tobytes())==desc['sha256'];parts.append([(q,{'n':len(q),'sha':sha(q.tobytes())})]);meta[mod]=[{'n':len(q),'sha':sha(q.tobytes())}]
  found=None;attempts=0;counts=set()
  for comb in itertools.product(*parts):
   n=sum(len(v[0]) for v in comb);counts.add(n)
   if n!=expected[sid][0]:continue
   q=np.concatenate([v[0] for v in comb]);q=q[np.lexsort((q['trend'],q['t']))];attempts+=1
   if sha(q.tobytes())==expected[sid][1]:found=q;break
  report[str(sid)]={'families':meta,'hash_attempts':attempts,'possible_row_counts':sorted(counts),'target_rows':expected[sid][0],'target_hash':expected[sid][1],'exact':found is not None}
  if found is not None:found.tofile(out/f'source15_symbol{sid}.bin')
  else:
   q=np.concatenate([v[-1][0] for v in parts]);q=q[np.lexsort((q['trend'],q['t']))];q.tofile(out/f'approx_symbol{sid}.bin');report[str(sid)]['approx_rows']=len(q);report[str(sid)]['approx_sha']=sha(q.tobytes())
  print('RESULT',sid,report[str(sid)]['exact'],attempts,'counts',sorted(counts),flush=True);(out/'audit.json').write_text(json.dumps(report,indent=2)+'\n');del raw,pre,pre_d,op,cr,parts
if __name__=='__main__':main()
