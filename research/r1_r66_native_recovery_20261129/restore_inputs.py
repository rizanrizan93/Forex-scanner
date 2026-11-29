"""Restore byte-verified native inputs from four private archives. No raw prices committed."""
from pathlib import Path
import gzip,hashlib,json,shutil,zipfile,gc
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent;ar=ROOT.parent/'rizan_inputs';out=ROOT/'native_inputs';out.mkdir(exist_ok=True);work=out/'raw';work.mkdir(exist_ok=True)
EXPECTED={'eur_2012_2026.csv':'710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5','xau_2012_2026.csv':'defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7','BTCUSD_M1.csv':'9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51'}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with zipfile.ZipFile(ar/'RIZAN_REPLAY_SETTLEMENT_2016_2026_20261017.zip') as z:
 for name in ('xau_2012_2026.csv','eur_2012_2026.csv'):
  with z.open('inputs/'+name) as src,(work/name).open('wb') as dest:shutil.copyfileobj(src,dest)
packed=b''.join(zipfile.ZipFile(ar/f'RIZAN_BTC_RAW_20261113_PART_{i}.zip').read(f'BTCUSD_M1.csv.gz.part{i}') for i in [1,2]);assert hashlib.sha256(packed).hexdigest()=='cb2742468de731d3ac785e0ad2bd96d3f419bbbc8cbef1ec7eaefb083b7fd6b4';(work/'BTCUSD_M1.csv').write_bytes(gzip.decompress(packed));del packed;assert sha(work/'BTCUSD_M1.csv')=='c217e367a22cab5f157d6d8a38828b9ada249f5a2d0657f20d204fee881c9504'
audit={}
with zipfile.ZipFile(ar/'RIZAN_NOVEMBER_REPLAY_AND_ENTRY_AUDIT_20261113.zip') as z:
 newbtc=pd.read_csv(z.open('november_research/data/BTCUSD_BITSTAMP_EXTENSION.csv'));newbtc.timestamp=pd.to_datetime(newbtc.timestamp,utc=True)
 for symbol,name in [('XAUUSD','xau_2012_2026.csv'),('EURUSD','eur_2012_2026.csv'),('BTCUSD','BTCUSD_M1.csv')]:
  old=pd.read_csv(work/name);old.timestamp=pd.to_datetime(old.timestamp,utc=True)
  if symbol=='BTCUSD':extension=newbtc[newbtc.timestamp>old.timestamp.iloc[-1]]
  else:
   new=pd.read_csv(z.open(f'november_research/data/broker/{symbol}_M1.csv'));new.timestamp=pd.to_datetime(new.timestamp,utc=True);original=old.timestamp.copy();corrected=original.dt.tz_localize(None).dt.tz_localize('Europe/London',ambiguous='raise',nonexistent='raise').dt.tz_convert('UTC');assert corrected.is_unique and corrected.is_monotonic_increasing
   if symbol=='XAUUSD':
    ix=np.searchsorted(original.astype('int64'),corrected.astype('int64'),side='right')-1;valid=ix>=0;ix=np.maximum(ix,0)
    for col in ('spread','roll','buy_ok','sell_ok'):
     values=old[col].to_numpy()[ix].copy();values[~valid]=.26 if col=='spread' else 0;old[col]=values
   old.timestamp=corrected;extension=new[new.timestamp>corrected.iloc[-1]].copy()
   if symbol=='XAUUSD':
    last=corrected.iloc[-1];days=pd.date_range(last.normalize()-pd.Timedelta(days=2),extension.timestamp.iloc[-1].normalize()+pd.Timedelta(days=2),freq='D').tz_convert('America/New_York').normalize().unique();rolltimes=[];weights=[]
    for day in days:
     at=day+pd.Timedelta(hours=17)
     if day.dayofweek<5 and at>last:rolltimes.append(at.value);weights.append(3 if day.dayofweek==2 else 1)
    counts=np.cumsum(weights);i=np.searchsorted(rolltimes,extension.timestamp.astype('int64'),side='right');extension['roll']=int(old['roll'].iloc[-1])+np.where(i>0,counts[np.maximum(i-1,0)],0);extension['spread']=.26;extension['buy_ok']=0;extension['sell_ok']=0
  joined=pd.concat([old,extension[list(old.columns)]],ignore_index=True);assert joined.timestamp.is_unique and joined.timestamp.is_monotonic_increasing;dest=out/name;joined.to_csv(dest,index=False);digest=sha(dest);audit[symbol]=dict(rows=len(joined),bytes=dest.stat().st_size,sha256=digest,expected=EXPECTED[name],matched=digest==EXPECTED[name],first=str(joined.timestamp.iloc[0]),last=str(joined.timestamp.iloc[-1]));(out/'restoration_audit.json').write_text(json.dumps(audit,indent=2));print('RESTORED',symbol,audit[symbol],flush=True);assert digest==EXPECTED[name],symbol;del old,joined;gc.collect()
