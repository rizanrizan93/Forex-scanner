"""Exact reconstruction from frozen 10402 tape and growth10510 grid. No price outcomes used."""
import sys,json,hashlib,copy
from pathlib import Path
import numpy as np
root,out=map(Path,sys.argv[1:3]);out.mkdir(parents=True,exist_ok=True)
def sha(b):return hashlib.sha256(b).hexdigest()
checks={'growth10510_grid.npz':'a632e3fa22df1cdf5a96d7a4413c6eef28c30e4e451460213d9c785c70b71f55','growth10510_results.json':'b157a06bdba7e8c79051ad495cba11bcfffa86efc5f9df1f697cb95d89e87ce0','native_seed/base10402_symbol0.bin':'b064bb2b093067f29aacef978a38c400aaaf67fdc3b28e456375d6625a508649','native_seed/base10402_symbol1.bin':'4a13b7b772354515d625965c9be90bb240074d8cfe18be73c6e92beaaae6b0d3'}
for name,h in checks.items():assert hashlib.file_digest((root/name).open('rb'),'sha256').hexdigest()==h,name
j=json.load(open(root/'growth10510_results.json'));p=next(x for x in j['picks'] if x['id']==10512);parent=next(x for x in json.load(open(root/'crosscombo10400_results.json'))['picks'] if x['id']==10402);a=np.load(root/'growth10510_grid.npz')['a'];DT=np.dtype([('t','<i8'),('idx','<i4'),('symbol','<i4'),('side','<i4'),('trend','<i4'),('atr','<f8'),('anchor','<f8')]);profile=copy.deepcopy(parent['profile']);g,f,buf=p['guard'];profile['Id']='GROWTH_10512_RETRO_BALANCED';profile['Seed'].update(Base=10512,GuardStart=g,GuardFactor=f,EntrySizingBuffer=buf);new=[[],[]]
for k,ch in enumerate(p['config'][1:]):
 if ch==0:continue
 mm=k+14;vi=(ch-1)//3;ri=(ch-1)%3;sl,tp,ho=j['vectors'][k][vi];mid=(mm-1)*4+ri+1;profile['Seed']['Modules'].append(dict(Id=mid,Sl=sl,Tp=tp,Hold=ho,Risk=ri));b=a[a[:,6]==mm];s=int(b[0,1]);q=np.zeros(len(b),DT);q['t']=b[:,0];q['symbol']=s;q['side']=b[:,2];q['trend']=1+(mid<<8);q['atr']=b[:,3];q['anchor']=b[:,4];new[s].append(q)
for s in range(2):
 old=np.fromfile(root/'native_seed'/f'base10402_symbol{s}.bin',DT);q=np.concatenate([old]+new[s]);q=q[np.lexsort((q['trend'],q['t']))];assert sha(q.tobytes())==p['tapes'][str(s)]['sha256'];q.tofile(out/f'base10512_symbol{s}.bin')
b=json.dumps([profile],indent=2).encode();assert sha(b)=='404e38a88b0a9c40001d24d65ae4121856fc21766afc70e98b57df990fd02021';(out/'profile10512.json').write_bytes(b);print('VERIFIED',p['tapes'],sha(b))
