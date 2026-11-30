"""Restore three frozen research candidates from the previous combination checkpoint.
Usage: python restore_modadapt10012.py <prior-checkpoint-root> <output-directory>
No raw price or future outcome after admission is accessed. Historical policy selection reused.
"""
import sys,json,copy,hashlib
from pathlib import Path
import numpy as np
root,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
def sha(b):return hashlib.sha256(b).hexdigest()
for f,h in {'alpha_combo9800_grid.npz':'9cb9873ca8fc70403f242d567ba7d01de736c5e29866b85c559edb7fac625875','native_runs/recovered_8952_b1/profiles.json':'ca1e8c50fbf43b4c8c97b964e0d7e71cb2a60a1a937dd2ce00a391951cf1b8b7','exit_combo9900_results.json':'a2c2367f15cb2f76b419903f84688e261b2b4c1cd52b7602680375dcff609d15'}.items():
 assert sha((root/f).read_bytes())==h,f
z=np.load(root/'alpha_combo9800_grid.npz');a,e,bank,sh=[z[k] for k in ['a','e','bank','sh']];m=a[:,6].astype(int);P=json.loads((root/'native_runs/recovered_8952_b1/profiles.json').read_text())[0];mods={x['Id']:x for x in P['Seed']['Modules']};mods.update({10:dict(Sl=2,Tp=4,Hold=3),11:dict(Sl=2,Tp=4,Hold=3)})
# 9810 arm: bank index 4; both alpha risks 4%; suppress weak new alpha only.
r=bank[4].copy();r[m>=10]=.04;r[(m>=10)&(sh[:,2,0]>=8)&(sh[:,2,1]<0)]=0
# The exact 9810 threshold index is 1, hence threshold 0.
base=bank[0].copy();base[m>=10]=.03;pol=[r,base,np.full(len(a),.04),np.full(len(a),.03),np.full(len(a),.02),np.zeros(len(a))]
ends=e[:,:,0].max(1);order=np.argsort(ends,kind='stable');hist={};h=np.zeros((len(a),3,3));p=0
for i in range(len(a)):
 while p<len(a) and ends[order[p]]<a[i,0]*60:
  k=order[p];assert k<i;v=np.where(e[k,:,11]>0,e[k,:,9],e[k,:,1])/np.maximum(e[k,:,4],1e-9);hist.setdefault(m[k],[]).append((v.mean(),min(v[1],v[3])));p+=1
 for w,win in enumerate([8,16,32]):
  v=hist.get(m[i],[])[-win:];h[i,w,0]=len(v)
  if v:h[i,w,1:]=np.mean(v,axis=0)
for w in range(3):
 for metric in [1,2]:
  for th in [-.25,0.,.25]:
   weak=(h[:,w,0]>=8)&(h[:,w,metric]<th)
   pol.extend([np.where(weak,0,r),np.where(weak,np.minimum(r,.02),r),np.where((h[:,w,0]>=8)&(h[:,w,metric]>th+.25),.04,np.where(weak,.02,r))])
pol=np.array(pol);dt=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);options={int(k):v for k,v in json.loads((root/'exit_combo9900_results.json').read_text())['options'].items()}
candidates=[(10001,'MODADAPT_10001_RETRO_GROWTH',[0,0,0,30,0,0,0,0,32,44,0,0],[0]*12,['2db1a667e4695a665e37f1cf94304bc9312211e83b074c1c1fa1353a47c0e20b','1b71ace604f842faf89e8270ec82aa277c3ee5320513aa25d99bdbd999aa0d58'],'344180263c489b2c54d76ee1c499c081a09bee0d9eb21004e3336e94931d96f9'),(10011,'JOINT_10011_RETRO_GROWTH',[0,0,0,30,0,0,0,51,32,44,0,0],[0,0,0,0,0,0,0,0,4,0,0,0],['68546dfd07409f3fde17cd2eecc40a172f580256e8fdde2cd9a9ebd7d4ce46cd','1b71ace604f842faf89e8270ec82aa277c3ee5320513aa25d99bdbd999aa0d58'],'7216580e68edf849f7d33a21abbe11c059069298fa2e0bc31bd071ec9cc1dcc6'),(10012,'JOINT_10012_RETRO_BALANCED',[0,0,0,30,0,0,0,53,32,44,0,0],[0,0,0,0,0,0,0,0,0,4,0,0],['bf58fbd5750ea2ab765bb1d1d896561e28c6eafa9c489f88cb6750431bc33fb1','1b71ace604f842faf89e8270ec82aa277c3ee5320513aa25d99bdbd999aa0d58'],'07ba1800349708534939ec1ed583a2232a4b43a2d390c0baf3e6bfa46bd3e2ad')]
for bid,name,c,vc,hashes,ph in candidates:
 r=pol[np.array(c)[m],np.arange(len(m))];p=copy.deepcopy(P);p['Id']=name;p['Seed'].update(Base=bid,GuardStart=.38,GuardFactor=.2,EntrySizingBuffer=.05);md={}
 for s in range(2):
  ix=np.flatnonzero((a[:,1]==s)&(r>0));q=np.zeros(len(ix),dt)
  for j,i in enumerate(ix):
   x=a[i];mm=int(x[6]);ri=int(round(r[i]*100))-2;mid=(mm-1)*4+ri+1
   if bid==10001:md[mid]=dict(mods[mm],Id=mid,Risk=ri)
   else:sl,tp,ho=options[mm][vc[mm]];md[mid]=dict(Id=mid,Sl=sl,Tp=tp,Hold=ho,Risk=ri)
   q[j]=(int(x[0]),0,s,int(x[2]),(int(x[5])&255)+(mid<<8),x[3],x[4])
  assert sha(q.tobytes())==hashes[s],(bid,s,sha(q.tobytes()));q.tofile(out/f'base{bid}_symbol{s}.bin')
 p['Seed']['Modules']=list(md.values());raw=json.dumps([p],indent=2).encode();assert sha(raw)==ph,(bid,sha(raw));(out/f'profile{bid}.json').write_bytes(raw);print('VERIFIED',bid,len(md),ph)
