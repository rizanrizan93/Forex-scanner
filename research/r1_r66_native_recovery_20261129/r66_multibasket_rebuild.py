"""Research only: R37/R38-inspired overlap variant, not original R66."""
import json,hashlib
from pathlib import Path
import numpy as np
from numba import njit
from r66_lineage_rebuild import gen,IDS,START,SPLIT,END,read,ARCH
ROOT=Path(__file__).resolve().parent
@njit
def run(a,mask,th,risks,guard,cap,limit,start,end):
 bal=100.;peak=100.;cp=100.;dd=0.;cd=0.;n=0;overlap=0;months=np.zeros(84,np.int64);active=np.zeros(2,np.bool_);pos=np.zeros((2,6));margin=0.;risk=0.
 for row in a:
  t,e,p,lo,hi,st,price,step,month,sym0,mid0=row
  if t<start:continue
  if t>=end:break
  for k in range(2):
   s=-1
   for j in range(2):
    if active[j] and pos[j,0]<t and (s<0 or pos[j,0]<pos[s,0]):s=j
   if s<0:break
   bal+=pos[s,1];active[s]=False;cp=max(cp,bal);cd=max(cd,1-bal/cp);peak=max(peak,bal);dd=max(dd,1-bal/peak)
  if bal<=0:break
  if e>=end:continue
  sym=int(sym0);mid=int(mid0);num=int(active[0])+int(active[1]);phase=0 if bal<th[0] else (1 if bal<th[1] else 2)
  if active[sym] or num>=limit or not mask[phase,mid]:continue
  rr=risks[phase];dr=1-bal/cp
  if guard and dr>.25:rr*=.5 if dr<.4 else .2
  um=0.;ur=0.
  for j in range(2):
   if active[j]:um+=pos[j,4];ur+=pos[j,5]
  q=np.floor(min(bal*rr/st,max(0.,bal*.05-ur)/st,max(0.,bal*.5-um)*200/price,(50000 if sym==0 else 50)*cap)/step)*step
  if q<step:continue
  active[sym]=True;pos[sym,0]=e;pos[sym,1]=q*p;pos[sym,2]=q*lo;pos[sym,3]=q*hi;pos[sym,4]=q*price/200;pos[sym,5]=q*st
  lower=bal;upper=bal
  for j in range(2):
   if active[j]:lower+=pos[j,2];upper+=pos[j,3]
  peak=max(peak,upper);dd=max(dd,1-lower/peak);n+=1;overlap+=num>0;months[int(month)]+=1;margin=max(margin,(um+pos[sym,4])/bal);risk=max(risk,(ur+pos[sym,5])/bal)
 for k in range(2):
  s=-1
  for j in range(2):
   if active[j] and (s<0 or pos[j,0]<pos[s,0]):s=j
  if s<0:break
  bal+=pos[s,1];active[s]=False;cp=max(cp,bal);cd=max(cd,1-bal/cp);peak=max(peak,bal);dd=max(dd,1-bal/peak)
 return bal,100*dd,100*cd,n,overlap,100*margin,100*risk,months

def pack(x):return dict(balance=x[0],dd_proxy_pct=x[1],closed_dd_pct=x[2],baskets=x[3],overlap=x[4],max_entry_margin_pct=x[5],max_planned_risk_pct=x[6],monthly=x[7].tolist())
def main():
 p={1:[],2:[]}
 for sym in (0,1):
  z=gen(read(sym),sym)
  for co in p:p[co]+=z[co]
 a={co:np.concatenate(p[co]) for co in p};a={co:v[np.lexsort((v[:,10],v[:,0]))] for co,v in a.items()};print('TAPE_COUNTS',[(co,len(v)) for co,v in a.items()],flush=True)
 base=json.loads((ROOT/'R66_LINEAGE_REBUILD_RESULTS.json').read_text())['rows'];rng=np.random.default_rng(6602);cfg=[]
 for i in range(1200):
  b=base[i%len(base)];sets=[list(x) for x in b['modules']]
  if i>=240:
   for j in range(3):
    if rng.random()<.7:
     z=set(sets[j]);m=int(rng.choice(IDS));z.symmetric_difference_update([m]);sets[j]=sorted(z or {m})
  r=dict(modules=sets,thresholds=b['thresholds'],risks=b['risks'],guard=bool(i//30%2),cap=[1,40][i//60%2],limit=1+i//120%2)
  args=(np.array([[int(m in z) for m in IDS] for z in sets],np.int8),np.array(r['thresholds'],float),np.array(r['risks']),r['guard'],r['cap'],r['limit']);r['train']=[pack(run(a[co],*args,START,SPLIT)) for co in (1,2)];score=min(x['balance'] for x in r['train']) if max(x['dd_proxy_pct'] for x in r['train'])<60 else -1;cfg.append((score,r))
 cfg.sort(key=lambda x:x[0],reverse=True);rows=[]
 for _,r in cfg[:40]:
  args=(np.array([[int(m in z) for m in IDS] for z in r['modules']],np.int8),np.array(r['thresholds'],float),np.array(r['risks']),r['guard'],r['cap'],r['limit']);r['holdout']=[pack(run(a[co],*args,SPLIT,END)) for co in (1,2)];r['continuous']=[pack(run(a[co],*args,START,END)) for co in (1,2)];rows.append(r)
 result=dict(status='APPROX_OVERLAP_NOT_ORIGINAL_R66',method='18 approximate R26/R29 tapes, M1 stop-first, one open basket per symbol, closed balance sizing, aggregate planned risk 5%, entry margin <=50%, hypothetical cap40, ex-post excursion proxy not synchronized native DD. No seed, native or MC.',train_cases=len(cfg),finalists=len(rows),tape_counts={str(co):len(v) for co,v in a.items()},rows=rows,archive_sha256=hashlib.sha256(ARCH.read_bytes()).hexdigest())
 (ROOT/'R66_MULTIBASKET_REBUILD_RESULTS.json').write_text(json.dumps(result,indent=2));print('BEST',[(r['continuous'][0]['balance'],r['continuous'][1]['balance'],r['continuous'][0]['dd_proxy_pct'],r['continuous'][0]['baskets'],r['holdout'][0]['balance'],r['holdout'][1]['balance'],r['limit'],r['continuous'][0]['overlap']) for r in rows[:10]],flush=True)
if __name__=='__main__':main()
