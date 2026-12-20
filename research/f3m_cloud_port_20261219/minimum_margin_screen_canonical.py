"""Historical price-only capacity screen, not a strategy backtest.
Uses the archived native replay spread/slippage/fee assumptions and user's
observed effective leverage; no live account or external services.
"""
import hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

root = Path(sys.argv[1])
out = Path(sys.argv[2])
canonical = (root/'A4_INPUT_VERIFIED.json').exists()
inputs = {
    'EURUSD': (root/('eur.csv' if canonical else 'inputs/eur_2012_2026.csv'),1000,200),
    'XAUUSD': (root/('xau.csv' if canonical else 'inputs/xau_2012_2026.csv'),1,200),
    'BTCUSD': (root/('btc.csv' if canonical else 'btc.csv.gz'),.01,50),
}
cutoff = pd.Timestamp('2026-10-09T20:59:00Z')
result = {'classification':'ARCHIVED_M1_PRICE_ONLY_MINIMUM_VOLUME_CAPACITY_SCREEN_NOT_STRATEGY_REPLAY',
          'cutoff_utc_exclusive': cutoff.isoformat(),'canonical_a4_inputs':canonical,
          'margin_admission_cap_fraction':0.5,'assumptions':{'fixed_equity_usd':[50,100],
          'leverage': {s:v[2] for s,v in inputs.items()},
          'minimum_units': {s:v[1] for s,v in inputs.items()},
          'spread':'EUR 0.00001, XAU archived row, BTC bid * 0.0005; spread unchanged in stress per frozen historical implementation',
          'fee_and_slippage_stress':'1x and 2x native modeled entry commission and slippage; not verified FP Markets fee schedule',
          'screen':'M1 open bid and modeled ask, one minimum-volume buy per asset, no existing positions; cost-adjusted ratio after immediate fill, not future PnL',
          'btc_session':'exclude weekends and Friday at/after 22 UTC, historical native session assumption, not broker-certified',
          'no_fills_no_signals_no_profit_claim':True},'inputs':{},'per_asset':{},'simultaneous':{}}
frames={}
def stats(m, c1,c2, idx):
    rows=len(m)
    if not rows:return None
    d={'rows':rows,'first_utc':idx.min().isoformat(),'last_utc':idx.max().isoformat(),
       'min_margin_usd':float(m.min()),'median_margin_usd':float(np.median(m)),'max_margin_usd':float(m.max())}
    for eq in (50,100):
        v={'pre_fill_cap_pass_pct':float((m<=eq*.5).mean()*100)}
        for cost,c in ((1,c1),(2,c2)):
            post=eq-c
            ratio=np.divide(m,post,out=np.full_like(m,np.inf),where=post>0)
            v[f'post_fill_within_cap_cost_{cost}x_pct']=float((ratio<=.5).mean()*100)
        d[str(eq)]=v
    return d

for sym,(path,volume,lev) in inputs.items():
    h=hashlib.file_digest(path.open('rb'),'sha256').hexdigest()
    cols=['timestamp','open']+(['spread'] if sym=='XAUUSD' else [])
    f=pd.read_csv(path,usecols=cols,dtype={'open':'float64','spread':'float64'})
    ts=pd.to_datetime(f.pop('timestamp'),utc=True)
    f.index=pd.DatetimeIndex(ts)
    if not f.index.is_monotonic_increasing or not f.index.is_unique:raise RuntimeError(f'{sym} timestamps not unique ascending')
    result['inputs'][sym]={'sha256_file_bytes':h,'raw_rows':len(f),'first_utc':f.index[0].isoformat(),'last_utc':f.index[-1].isoformat()}
    f=f.loc[(f.index>=pd.Timestamp('2012-01-01T00:00:00Z'))&(f.index<cutoff)]
    if sym=='BTCUSD':f=f.loc[(f.index.dayofweek<5)&~((f.index.dayofweek==4)&(f.index.hour>=22))]
    bid=f['open'].to_numpy()
    spread=f['spread'].to_numpy() if sym=='XAUUSD' else np.full(len(f),.00001) if sym=='EURUSD' else bid*.0005
    ask=bid+spread
    slip=np.full(len(f),.05 if sym=='XAUUSD' else .00001) if sym!='BTCUSD' else bid*.0001
    fee=np.full(len(f),.03 if sym=='XAUUSD' else .00003) if sym!='BTCUSD' else (ask+slip)*.0005
    fee2=fee*2 if sym!='BTCUSD' else (ask+2*slip)*.0005*2
    a=pd.DataFrame({'m':volume*ask/lev,'c1':volume*(spread+slip+fee),'c2':volume*(spread+2*slip+fee2)},index=f.index)
    if not np.isfinite(a.to_numpy()).all() or (a['m']<=0).any():raise RuntimeError('invalid inputs')
    frames[sym]=a
    result['per_asset'][sym]={str(year):stats(x.m.to_numpy(),x.c1.to_numpy(),x.c2.to_numpy(),x.index) for year,x in a.groupby(a.index.year)}
    print(sym,len(a),flush=True)
for symbols in [('EURUSD','XAUUSD'),('EURUSD','BTCUSD'),('XAUUSD','BTCUSD'),('EURUSD','XAUUSD','BTCUSD')]:
    aligned=pd.concat([frames[s] for s in symbols],axis=1,join='inner',keys=symbols)
    m=aligned.xs('m',axis=1,level=1).sum(axis=1);c1=aligned.xs('c1',axis=1,level=1).sum(axis=1);c2=aligned.xs('c2',axis=1,level=1).sum(axis=1)
    result['simultaneous']['+'.join(symbols)]={str(year):stats(m.loc[x.index].to_numpy(),c1.loc[x.index].to_numpy(),c2.loc[x.index].to_numpy(),x.index) for year,x in m.groupby(m.index.year)}
    print('+'.join(symbols),len(m),flush=True)
out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
