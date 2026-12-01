"""Terminal-only financial audit; moving-block sampled-equity bootstrap, not real-tick MC."""
import argparse,gzip,hashlib,json,math,os,tempfile
from pathlib import Path
from datetime import datetime
import numpy as np

def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def atomic(p,obj):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',dir=p.parent,delete=False) as f:
        tmp=f.name;json.dump(obj,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
def mc(e,block,paths=4000,seed=20261201):
    r=np.diff(np.log(e));n=len(r);require(n>=block,'insufficient equity observations');rng=np.random.default_rng(seed);dd=[]
    for i in range(0,paths,64):
        k=min(64,paths-i);ix=(rng.integers(0,n-block+1,size=(k,(n+block-1)//block))[:,:,None]+np.arange(block)).reshape(k,-1)[:,:n]
        v=np.cumsum(r[ix],axis=1);peak=np.maximum.accumulate(np.maximum(v,0),axis=1);dd.extend((1-np.exp(v-peak)).max(axis=1))
    a=np.asarray(dd);return dict(block=block,paths=paths,seed=seed,p95_dd_pct=float(np.percentile(a,95)*100),breach_60_count=int(np.sum(a>=.6)))
REF={(2026,1):(2889121804.3127027,51.939758844627946,2846,492013),(2020,1):(27911439.425173026,51.939758844627946,2010,18681),(2020,2):(8171010.353622917,58.893400931121555,2001,9132)}
def audit(p,year,cost,paths):
    with gzip.open(p,'rt') as f:r=json.load(f)
    s=r['Summary'];c=s['cfg'];a=r['Annual'];d=r['Diagnostics'];cut={2020:'2020-12-31T21:59:00Z',2026:'2026-11-13T03:00:00Z'}[year]
    require(s['ActualCutoff']==cut and c['LastYear']==year and c['Cost']==cost,'wrong cutoff/scenario')
    require(c['Leverage']==200 and c['Xau'] and c['Eur'] and c['Btc'] and not c['Adverse'] and not c['Bypass'],'scenario mismatch')
    require(s['TotalContributions']==100 and not r['CashFlows'] and a[0]['Start']==100,'wallet reset or contribution')
    require(s['ClockMonotonic'] and not s['ErrorCount'] and not s['Quarantined'] and not s['AccountingBlock'] and not r['Errors'] and not r['Open'] and not s['OpenPositions'],'nonterminal/error state')
    require([x['Year'] for x in a]==list(range(2012,year+1)),'missing annual ledger')
    require(all(x['Deposits']==0 for x in a),'annual deposits')
    require(all(math.isclose(a[i]['End'],a[i+1]['Start'],abs_tol=.01,rel_tol=1e-12) for i in range(len(a)-1)),'annual wallet continuity')
    require(math.isclose(a[-1]['End'],s['EndingBalance'],abs_tol=.01,rel_tol=1e-12),'terminal annual mismatch')
    require(len(r['OrderLedger'])==s['Orders'] and len(r['Ledger'])==s['Baskets']==s['AcceptedBaskets'],'order/basket count')
    residual=100+math.fsum(x['NetProfit'] for x in r['OrderLedger'])-s['EndingBalance'];require(abs(residual)<max(.01,abs(s['EndingBalance'])*1e-10),'P&L mismatch')
    e=np.asarray([x['Equity'] for x in r['EquityCurve']],float);require(np.all(np.isfinite(e)) and np.all(e>0),'invalid equity marks')
    ts=[datetime.fromisoformat(x['At'].replace('Z','+00:00')) for x in r['EquityCurve']];require(all(x<=y for x,y in zip(ts,ts[1:])),'equity time order')
    ref=REF.get((year,cost));parity=None if ref is None else (abs(s['EndingBalance']-ref[0])<.01 and abs(s['MaxEquityDDPct']-ref[1])<1e-8 and s['Baskets']==ref[2] and s['Orders']==ref[3])
    m=[mc(e,b,paths) for b in (12,24,48,96)]
    return dict(classification='FULL_NATIVE_TERMINAL_SYNTHETIC_M1' if year==2026 else 'BOUNDED_2020_TERMINAL_ONLY',receipt_sha256=sha(p),year=year,cost=cost,cutoff=cut,balance=s['EndingBalance'],floating_dd_pct=s['MaxEquityDDPct'],margin_pct=s['MaxObservedMarginPct'],orders=s['Orders'],baskets=s['Baskets'],pf=s['PF'],max_positions=d['MaximumSimultaneousPositions'],ledger_residual=residual,reference_parity=parity,equity_marks=len(e),mc=m,observed_risk_pass=s['MaxEquityDDPct']<60 and s['MaxObservedMarginPct']<=50,mc_p95_risk_pass=all(x['p95_dd_pct']<60 for x in m),release_authorized=False,blockers=['retrospective Phase A admission','actual broker capacity not certified','independent forward/OOS and trading-authority integration not certified'],annual=a)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('receipt',type=Path);p.add_argument('--year',type=int,choices=[2020,2026],default=2026);p.add_argument('--cost',type=int,choices=[1,2],required=True);p.add_argument('--paths',type=int,default=4000);p.add_argument('--output',type=Path,required=True);a=p.parse_args();require(a.paths>=1,'paths');res=audit(a.receipt,a.year,a.cost,a.paths);atomic(a.output,res);print(json.dumps({k:v for k,v in res.items() if k!='annual'},indent=2))
