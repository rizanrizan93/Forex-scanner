import gzip
import json
import math
from collections import defaultdict
from pathlib import Path
import os

import numpy as np
import pandas as pd

root = Path(__file__).parent
inputs = Path(os.environ.get('RIZAN_INPUTS','/workspace/scratch/5cedb7096ebe/replay_recovery/inputs'))
files = {'EURUSD':'eur_2012_2026.csv','XAUUSD':'xau_2012_2026.csv','BTCUSD':'BTCUSD_M1.csv'}
out = root / 'regimes'
out.mkdir(exist_ok=True)
for symbol,name in files.items():
    pieces = []
    for chunk in pd.read_csv(inputs/name,usecols=[0,4],chunksize=500000):
        at = pd.to_datetime(chunk.iloc[:,0],utc=True).dt.floor('4h')
        pieces.append(chunk.iloc[:,1].groupby(at).agg(['last','size']))
    bars = pd.concat(pieces).groupby(level=0).agg({'last':'last','size':'sum'})
    bars = bars[bars['size']>=180].iloc[:-1]
    prev=fast=slow=vol=0.0
    previous_regime=''
    repeats=0
    rows=[]
    for i,(at,close) in enumerate(bars['last'].items(),1):
        move=abs(math.log(close/prev)) if prev else 0.
        old_fast=fast
        fast=close if i==1 else fast+2/21*(close-fast)
        slow=close if i==1 else slow+2/81*(close-slow)
        spread=(fast-slow)/close
        threshold=max(.0005,vol*1.25)
        regime='Warmup'
        if i>=80:
            regime=('Shock' if vol>0 and move>3.5*vol else 'Range' if abs(spread)<=threshold else
                    'Uptrend' if spread>threshold and fast>old_fast else 'Downtrend' if spread< -threshold and fast<old_fast else 'Transition')
        repeats=repeats+1 if regime==previous_regime else 1
        previous_regime=regime
        rows.append((at+pd.Timedelta(hours=4),regime if repeats>=2 or regime in ('Shock','Warmup') else 'Transition'))
        vol=move if i==2 else vol+(move-vol)/20
        prev=close
    pd.DataFrame(rows,columns=['time','regime']).to_csv(out/f'{symbol}.csv',index=False)
    print(symbol,len(rows),flush=True)
