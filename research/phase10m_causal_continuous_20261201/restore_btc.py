import zipfile,gzip,io,hashlib,shutil,json
from pathlib import Path
D=Path(__file__).resolve().parent;P=D.parent/'phase10m_inputs';packed=b''.join(zipfile.ZipFile(P/f'RIZAN_BTC_RAW_20261113_PART_{i}.zip').read(f'BTCUSD_M1.csv.gz.part{i}') for i in (1,2));assert hashlib.sha256(packed).hexdigest()=='cb2742468de731d3ac785e0ad2bd96d3f419bbbc8cbef1ec7eaefb083b7fd6b4'
p=D/'inputs/BTCUSD_M1.csv';n=0
with gzip.GzipFile(fileobj=io.BytesIO(packed)) as f,p.open('wb') as out:
 for line in f:
  out.write(line);n+=1
  if n==2:first=line.decode().split(',')[0]
last=line.decode().split(',')[0];res=dict(rows=n-1,first=first,last=last,sha256=hashlib.file_digest(p.open('rb'),'sha256').hexdigest());print(res,flush=True);(D/'BTC_AUDIT.json').write_text(json.dumps(res,indent=2))
