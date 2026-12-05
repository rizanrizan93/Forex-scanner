#!/usr/bin/env python3
"""CP14D paired seed signal shadow screening; no sizing/wallet or native execution."""
import collections,hashlib,json,pathlib,math
import numpy as np,pandas as pd
from numba import njit
P=pathlib.Path(__file__).resolve().parent
DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')])
END=pd.Timestamp('2019-01-01T00:00:00Z'); START=pd.Timestamp('2016-01-01T00:00:00Z'); split=int(START.value//60_000_000_000)
# Reuse exact archived shadow fill function body; deliberately no execution or future-mask logic.
s= (P/'cp12a_seed.py').read_text(); block=s[s.index('@njit(cache=True)\ndef shadow('):s.index('\ndef select(')].replace('@njit(cache=True)','@njit(cache=False)');exec(compile(block,'cp12a_seed.py','exec'))
mods={m['Id']:m for m in json.loads((P/'cp12d/profile.json').read_text())[0]['Seed']['Modules']}
sha=lambda p:hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()

def metrics(rows):
 good=[r for r in rows if not r['censored']]; kept=[r for r in good if r['allow']]; veto=[r for r in good if not r['allow']]
 def desc(z):
  v={}
  for k in ('r1','r2','worst'):
   x=np.array([r[k] for r in z]);v[k]={'mean':float(x.mean()) if len(x) else None,'sum':float(x.sum()),'positive':int((x>0).sum()),'negative':int((x<0).sum())}
  return {'n':len(z),**v}
 return {'signals':len(rows),'censored':len(rows)-len(good),'fixed':desc(good),'allowed':desc(kept),'vetoed':desc(veto)}

def main():
 rows=[];audit={}
 for sid,name in [(0,'eur_2012_2026.csv'),(1,'xau_2012_2026.csv')]:
  fn=P/'november_research/data/corrected'/name
  cols=['timestamp','open','high','low']+(['spread'] if sid else [])
  # Physical truncation of data before calculating any outcomes.
  frames=[]
  for d in pd.read_csv(fn,usecols=cols,chunksize=400000):
   d['timestamp']=pd.to_datetime(d.timestamp,utc=True);d=d[d.timestamp<END];frames.append(d)
   if len(d)<400000:break
  d=pd.concat(frames,ignore_index=True);del frames
  t=d.timestamp.array.asi8//60_000_000_000; assert np.all(np.diff(t)>0)
  o,h,l=(d[k].to_numpy() for k in ['open','high','low']);sp=d.spread.to_numpy() if sid else np.full(len(d),.00001)
  tape=P/'cp12a/FIXED/seed'/f'base41230_symbol{sid}.bin';q=np.fromfile(tape,DT);audit[str(sid)]={'tape_sha256':sha(tape),'rows':len(q),'data_rows':len(d)}
  for x in q:
   at=int(x['t']);i=np.searchsorted(t,at);assert i<len(t) and t[i]==at
   m=int(x['trend'])>>8;c=mods[m];sl={1:.75,2:1.25}[c['Sl']];tp={4:5.,5:8.}[c['Tp']];hold={3:240,4:480}[c['Hold']];side=int(x['side']);atr=float(x['atr']);anchor=float(x['anchor'])
   slip=(.00001 if sid==0 else .05)*2;fee=(.00003 if sid==0 else .03)*2;spread=sp[i]*2;entry=o[i]+(spread if side>0 else 0)+side*slip
   dist=max(sl*atr,side*(entry-anchor-(spread if side<0 else 0)),.00005 if sid==0 else .5)
   ratio=(spread+2*slip+2*fee)/dist;allow=bool(math.isfinite(ratio) and ratio<=.25)
   a,r=shadow(t,o,h,l,sp,i,side,atr,anchor,sid,sl,tp,hold,1);b,u=shadow(t,o,h,l,sp,i,side,atr,anchor,sid,sl,tp,hold,2)
   rows.append(dict(t=at,sid=sid,family=m,ratio=float(ratio),allow=allow,r1=float(r),r2=float(u),worst=float(min(r,u)),censored=bool(max(a,b)==9223372036854775807)))
  print('SHADOW',sid,len(q),flush=True);del d,t,o,h,l,sp
 assert len(rows)==3997
 res={'classification':'paired M1 shadow stop/target/expiry screen, not native wallet replay; historical signal family membership; overlapping outcomes', 'prereg':'859278d45ed7a1299c6a4a72add392b013b7aae2','inputs':audit,'signals':len(rows),'cost_evaluations':2*len(rows),'all':metrics(rows),'2012_2015':metrics([r for r in rows if r['t']<split]),'2016_2018':metrics([r for r in rows if r['t']>=split]),'by_symbol':{str(sid):metrics([r for r in rows if r['sid']==sid]) for sid in (0,1)}}
 (P/'CP14D_SHADOW.json').write_text(json.dumps(res,indent=2)+'\n');(P/'CP14D_SHADOW_ROWS.json').write_text(json.dumps(rows,separators=(',',':'))+'\n');print(json.dumps(res,indent=2))
if __name__=='__main__':main()
