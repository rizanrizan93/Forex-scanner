"""Restore Phase A inputs from original private archives; never commit market CSVs."""
import argparse,gzip,hashlib,io,json,zipfile
from pathlib import Path
import pandas as pd,numpy as np
A=argparse.ArgumentParser();A.add_argument('archives',type=Path);A.add_argument('out',type=Path);p=A.parse_args();p.out.mkdir(parents=True,exist_ok=True)
L=json.loads(Path(__file__).with_name('FREEZE_LOCK.json').read_text())
cut=pd.Timestamp('2019-01-04',tz='UTC')
def finish(d,name):
 target=p.out/name;d.to_csv(target,index=False)
 with target.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 assert len(d)==L['inputs'][name]['rows'] and h==L['inputs'][name]['sha256'],(name,len(d),h)
 print('INPUT_VERIFIED',name,len(d),h,flush=True)
with zipfile.ZipFile(p.archives/'RIZAN_REPLAY_SETTLEMENT_2016_2026_20261017.zip') as z:
 for name in ['xau_2012_2026.csv','eur_2012_2026.csv']:
  if (p.out/name).exists():
   with (p.out/name).open('rb') as f: h=hashlib.file_digest(f,'sha256').hexdigest()
   if h==L['inputs'][name]['sha256']:
    print('INPUT_ALREADY_VERIFIED',name,h,flush=True);continue
  old=pd.read_csv(z.open('inputs/'+name));old.timestamp=pd.to_datetime(old.timestamp,utc=True);original=old.timestamp.copy();corrected=original.dt.tz_localize(None).dt.tz_localize('Europe/London',ambiguous='raise',nonexistent='raise').dt.tz_convert('UTC');assert corrected.is_unique and corrected.is_monotonic_increasing
  if name.startswith('xau'):
   ix=np.searchsorted(original.astype('int64'),corrected.astype('int64'),side='right')-1;valid=ix>=0;ix=np.maximum(ix,0)
   for col in ('spread','roll','buy_ok','sell_ok'):
    values=old[col].to_numpy()[ix].copy();values[~valid]=.26 if col=='spread' else 0;old[col]=values
  old.timestamp=corrected;finish(old[old.timestamp<cut],name);del old,original,corrected
packed=b''.join(zipfile.ZipFile(p.archives/f'RIZAN_BTC_RAW_20261113_PART_{i}.zip').read(f'BTCUSD_M1.csv.gz.part{i}') for i in [1,2]);assert hashlib.sha256(packed).hexdigest()=='cb2742468de731d3ac785e0ad2bd96d3f419bbbc8cbef1ec7eaefb083b7fd6b4'
with gzip.GzipFile(fileobj=io.BytesIO(packed)) as f:
 d=pd.read_csv(f,nrows=44640);d.timestamp=pd.to_datetime(d.timestamp,utc=True);finish(d,'BTCUSD_M1.csv')
