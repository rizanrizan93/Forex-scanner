"""Read-only file metadata inventory; never opens credentials or broker sessions."""
import json
import os
import time
from pathlib import Path

SKIP = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', '.cache', 'proc', 'sys', 'dev'}
DATA_EXT = ('.csv', '.csv.gz', '.parquet', '.h5', '.hdf5', '.bi5', '.feather')
WORDS = ('xau', 'eur', 'btc', 'price', 'tick', 'm1', 'dukascopy', 'trendbar')

def frozen_candidates():
    found=[];visited=0;deadline=time.monotonic()+30
    names={'xau.csv','eur.csv','btc.csv','xauusd_m1.csv','eurusd_m1.csv','btcusd_m1.csv'}
    for root in ('/opt','/home/Rizanrizan','/var/lib','/tmp'):
        for parent,dirs,files in os.walk(root,followlinks=False):
            dirs[:]=[d for d in dirs if d not in SKIP and not d.startswith('.')]
            visited+=len(files)
            if time.monotonic()>deadline or visited>600000:return {'truncated':True,'files':found,'visited':visited}
            for name in files:
                if name.lower() not in names:continue
                path=Path(parent)/name
                try:
                    size=path.stat().st_size
                    with path.open('rb') as stream:
                        header=stream.readline(512).decode(errors='replace').strip()
                        first=stream.readline(512).decode(errors='replace').strip()
                        stream.seek(max(0,size-2048))
                        tail=stream.read().splitlines()
                        last=tail[-1].decode(errors='replace')[:220] if tail else ''
                    found.append({'path':str(path),'bytes':size,'header':header,'first':first,'last':last})
                except OSError:continue
                if len(found)>=45:return {'truncated':True,'files':found,'visited':visited}
    return {'truncated':False,'files':found,'visited':visited}

def inventory():
    deadline = time.monotonic() + 25
    found = []
    visited = 0
    for root in ('/opt', '/var/lib', '/home/Rizanrizan'):
        if not Path(root).is_dir():
            continue
        for parent, dirs, names in os.walk(root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith('.'))
            if time.monotonic() > deadline or visited > 300000:
                return {'truncated': True, 'files': found, 'visited': visited}
            visited += len(names)
            for name in sorted(names):
                path = Path(parent) / name
                lower = str(path).lower()
                if name.lower().endswith(DATA_EXT) and any(word in lower for word in WORDS):
                    try:
                        stat = path.stat()
                    except OSError:
                        continue
                    found.append({'path': str(path), 'bytes': stat.st_size})
                    if len(found) >= 180:
                        return {'truncated': True, 'files': found, 'visited': visited}
    return {'truncated': False, 'files': found, 'visited': visited}

if __name__ == '__main__':
    print('F3M_FROZEN_PRICE_CANDIDATES ' + json.dumps(frozen_candidates(), separators=(',', ':')), flush=True)
