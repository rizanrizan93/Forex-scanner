#!/usr/bin/env python3
"""Actual bounded CP33 Seed control/ablation receipt audit, not full qualification."""
import argparse,gzip,hashlib,json,math
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
CUTOFF='2018-12-31T21:59:00Z'
PIN={1:'e0965272e6274c5cdd8063a323cda5f26ca2de0349116ae0bc66b8adee596aca',2:'33cb20933c55a22e6a5bd94a6ee455369e56081f8bbba5c2d6719b26b12f8bff'}
CAP={'CONTROL':.06,'SEED04':.04,'SEED025':.025}
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):
    with gzip.open(p,'rt') as f:return json.load(f)
def require(b,why):
    if not b:raise ValueError(why)
def prefix(j,cut):
    return {'orders':[x for x in j['OrderLedger'] if x['ClosingTime']<cut],'equity':[x for x in j['EquityCurve'] if x['At']<cut],'baskets':[x for x in j['Ledger'] if x['Exit']<cut]}
def check_control(a,b):
    x,y=prefix(a,CUTOFF),prefix(b,CUTOFF)
    require(x==y,'PHYSICAL_PREFIX_MISMATCH')
    return {k:len(v) for k,v in x.items()}
def monte(j):
    s=j['Summary'];v=np.array([x['Equity'] for x in j['EquityCurve']],float)
    if v[0]!=100:v=np.r_[100,v]
    if v[-1]!=s['EndingEquity']:v=np.r_[v,s['EndingEquity']]
    require(len(v)>97 and np.all(np.isfinite(v)) and np.all(v>0),'invalid MC marks')
    r=np.diff(np.log(v));n=len(r);out={}
    for block in (12,24,48,96):
        rng=np.random.default_rng(20261202+block);m=math.ceil(n/block);vals=[]
        for _ in range(40):
            ix=(rng.integers(0,n-block+1,size=(100,m))[:,:,None]+np.arange(block)).reshape(100,-1)[:,:n]
            x=np.cumsum(r[ix],axis=1);x=np.c_[np.zeros(len(x)),x]
            dd=1-np.exp(x-np.maximum.accumulate(x,axis=1));vals.extend(dd.max(axis=1))
        a=np.array(vals);out[str(block)]={'paths':4000,'p95':float(np.quantile(a,.95)*100),'breach60':int((a>=.6).sum())}
    return out

def audit(arm,cost):
    d=ROOT/'seed_train_2012_2018'/'runs'/f'{arm}_B{cost}';p=d/f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz'
    require((d/'exit_code').read_text().strip()=='0','runtime failed');j=read(p);s=j['Summary'];g=json.loads((d/'receipt.json.v5_gate.json').read_text());c=s['cfg']
    require(c['Cost']==cost and c['LastYear']==2018 and c['Leverage']==200 and s['ActualCutoff']==CUTOFF,'wrong window/config/cutoff')
    require(s['TotalContributions']==100 and not j['CashFlows'] and not j['Errors'] and not j['Open'] and not s['ErrorCount'] and not s['OpenPositions'] and not s['Quarantined'] and not s['AccountingBlock'] and s['ClockMonotonic'],'invalid terminal')
    require(j['SeedAudit']['Enabled'] and j['SeedAudit']['GraduatedUtc'] is None and not j['SeedAudit']['GrowthEnabled'] and s['BtcBaskets']==0,'not Seed-only realized history')
    require(all(x['SymbolName'] in ('XAUUSD','EURUSD') and x['Label'].startswith('RZSEED|') for x in j['OrderLedger']),'unexpected order')
    require(g['cp33Factor']==arm and g['seedCap']==CAP[arm] and g['Unresolved']==0 and g['growthConfig']['PositionLimit'] is None,'wrong gate arm')
    require(g['growthConfig']['SymbolStressCap']==.04 and g['growthConfig']['PortfolioStressCap']==.10 and g['growthConfig']['MarginCap']==.5 and g['growthConfig']['Stress']==1.5,'hard limits changed')
    require([x['Year'] for x in j['Annual']]==list(range(2012,2019)) and all(x['Deposits']==0 for x in j['Annual']),'annual ledger invalid')
    residual=100+math.fsum(x['NetProfit'] for x in j['OrderLedger'])-s['EndingBalance'];require(abs(residual)<max(.01,abs(s['EndingBalance'])*1e-10),'ledger mismatch')
    pref=None
    if arm=='CONTROL':
        r=ROOT/f'runs/CP33_CONTROL_CP17_B{cost}/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz'
        require(sha(r)==PIN[cost],'full CP17 reference changed');pref=check_control(read(r),j)
    mc=monte(j);worst=max(x['p95'] for x in mc.values());freq=s['AcceptedBaskets']/84
    gates={'profit':s['EndingBalance']>100,'dd':s['MaxEquityDDPct']<60,'mc':worst<60,'margin':s['MaxObservedMarginPct']<=50,'frequency':freq>=15}
    result={'classification':'Actual bounded Seed diagnostic, $100 continuous within 2012–2018; legacy retrospective selected seed; not full 2012–2026 or independent OOS; MC sampled equity not market paths','arm':arm,'cost':cost,'receipt_sha256':sha(p),'control_prefix_exact_counts':pref,'balance':s['EndingBalance'],'dd':s['MaxEquityDDPct'],'margin':s['MaxObservedMarginPct'],'baskets':s['AcceptedBaskets'],'basket_month':freq,'peak_positions':j['Diagnostics']['MaximumSimultaneousPositions'],'ledger_residual':residual,'mc':mc,'mc_worst':worst,'gates':gates,'all_numeric_gates':all(gates.values())}
    with (d/'seed_train_audit.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('arm',choices=CAP);p.add_argument('cost',type=int,choices=[1,2]);a=p.parse_args();print(json.dumps(audit(a.arm,a.cost),indent=2))
