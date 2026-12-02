#!/usr/bin/env python3
"""Descriptive regime coverage on canonical tapes; never a P&L backtest.
Signal is classified using strictly earlier UTC daily bar and trailing features.
Fixed diagnostic rule, not tuned or validated for trading.
"""
import collections,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent
cut='2026-11-13T03:00:00Z'
feeds={'XAU':('xau_2012_2026.csv','runs/fresh_xau_tape.json'),'EUR':('eur_2012_2026.csv','runs/fresh_eur_tape.json'),'BTC':('BTCUSD_M1.csv','runs/CP33_CONTROL_V4_B1/receipt.json.btc_signals.json')}

def daily(path):
    chunks=[]
    for c in pd.read_csv(path,usecols=['timestamp','close'],chunksize=200000):
        c['day']=c.timestamp.str.slice(0,10)
        chunks.append(c.groupby('day',sort=False).close.last())
    close=pd.concat(chunks).groupby(level=0,sort=True).last().astype(float)
    assert close.index.is_unique and close.index.is_monotonic_increasing and (close>0).all()
    d=pd.DataFrame({'day':pd.to_datetime(close.index),'close':close.to_numpy()})
    d['ema50']=d.close.ewm(span=50,min_periods=50,adjust=False).mean()
    d['ema200']=d.close.ewm(span=200,min_periods=200,adjust=False).mean()
    d['ret20']=d.close.pct_change(20)
    d['rv20']=np.log(d.close).diff().rolling(20,min_periods=20).std()
    d['rv90_prior252']=d.rv20.shift(1).rolling(252,min_periods=252).quantile(.9)
    d['regime']=np.select([(d.close>d.ema50)&(d.ema50>d.ema200)&(d.ret20>0),(d.close<d.ema50)&(d.ema50<d.ema200)&(d.ret20<0)],['BULL','BEAR'],default='MIXED')
    d.loc[d.ema200.isna(),'regime']='UNKNOWN'
    d['volatility']=np.where(d.rv90_prior252.isna(),'UNKNOWN',np.where(d.rv20>d.rv90_prior252,'HIGH','NORMAL'))
    return d

def audit():
    out={'classification':'canonical historical tape diagnostic using strictly earlier UTC daily closes; no P&L, expectancy, candidate or independent OOS claim; XAU source excludes attached addon families','rule':'BULL close>EMA50>EMA200 and ret20>0; BEAR inverse and ret20<0; MIXED otherwise; HIGH trailing20 log-return std above prior252-day 90th percentile; all signal joins exclude same UTC day','period':['2020-01-01',cut],'symbols':{}}
    for sym,(filename,tapename) in feeds.items():
        d=daily(P/'native_inputs'/filename);p=P/tapename;t=json.loads(p.read_text());sig=t['Signals'] if 'Signals' in t else list(t.values());sig=[x for x in sig if '2020-01-01'<=x['At']<=cut]
        s=pd.DataFrame(sig);s['signal_day']=pd.to_datetime(s.At.str.slice(0,10));s=s.sort_values('signal_day')
        a=pd.merge_asof(s,d.sort_values('day'),left_on='signal_day',right_on='day',direction='backward',allow_exact_matches=False)
        assert len(a)==len(s) and a.day.notna().all() and (a.day<a.signal_day).all()
        c=collections.Counter((r.regime,'BUY' if r.Side==1 else 'SELL',r.volatility) for r in a.itertuples())
        rows=[{'regime':g,'side':side,'volatility':v,'signals':n} for (g,side,v),n in sorted(c.items())]
        out['symbols'][sym]={'daily_bars':len(d),'signals':len(s),'strict_prior_day_join':True,'counts':rows,'tape_sha256':hashlib.file_digest(p.open('rb'),'sha256').hexdigest()}
        print(sym, len(d),len(s),dict(collections.Counter(a.regime)),flush=True)
    return out
if __name__=='__main__':
    out=audit();p=P/'runs/CP33_CONTROL_V4_B1/checkpoints/source_regime_coverage.json';p.write_text(json.dumps(out,indent=2)+'\n');print('SHA256',hashlib.file_digest(p.open('rb'),'sha256').hexdigest(),flush=True)
