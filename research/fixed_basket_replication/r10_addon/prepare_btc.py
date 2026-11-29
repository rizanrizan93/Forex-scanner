import os, zipfile, hashlib
from pathlib import Path
d=Path(os.environ.get('RIZAN_RAW_DIR','./raw')); out=Path(os.environ.get('RIZAN_OUT_DIR','.'))/'BTCUSD_M1.csv.gz'
with out.open('wb') as f:
 for i in (1,2):
  with zipfile.ZipFile(d/f'RIZAN_BTC_RAW_20261113_PART_{i}.zip') as z: f.write(z.read(f'BTCUSD_M1.csv.gz.part{i}'))
assert hashlib.sha256(out.read_bytes()).hexdigest()=='cb2742468de731d3ac785e0ad2bd96d3f419bbbc8cbef1ec7eaefb083b7fd6b4'
print('BTC input verified')
