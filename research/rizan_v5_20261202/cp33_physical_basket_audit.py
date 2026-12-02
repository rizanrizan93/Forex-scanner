#!/usr/bin/env python3
"""Match physical order fills to exact basket identity from .NET ticks in labels.
Descriptive historical accounting; no causal claim or live capacity guarantee.
"""
import argparse,collections,datetime,gzip,hashlib,json,math,statistics
from pathlib import Path
EPOCH=datetime.datetime(1,1,1,tzinfo=datetime.timezone.utc)
PREFIX={'XAUUSD':'RZXRC1','EURUSD':'RZEF245','BTCUSD':'RZBTC8500283'}
def key_from_label(o):
    parts=o['Label'].split('|');sym=o['SymbolName'];assert parts[0]==PREFIX[sym] and parts[1].isdigit()
    ticks=int(parts[1]);assert ticks%10==0
    d=EPOCH+datetime.timedelta(microseconds=ticks//10)
    return sym,d.isoformat().replace('+00:00','Z')
def read(p):
    with gzip.open(p,'rt') as f:j=json.load(f)
    s=j['Summary'];assert s['ActualCutoff']=='2026-11-13T03:00:00Z' and s['TotalContributions']==100 and not j['CashFlows'] and not j['Errors'] and not j['Open'] and not s['Quarantined']
    ledger={};ambiguous=set()
    for b in j['Ledger']:
        if b['Entry'][:4]<'2020' or b['AcceptedChildren']<=0:continue
        k=(b['Symbol'],b['Entry'])
        if k in ledger:ambiguous.add(k)
        ledger[k]=b
    assert not ambiguous,'ambiguous ledger key'
    physical=collections.defaultdict(lambda:[0,0.,0.,0.,0.])
    outside=[]
    for o in j['OrderLedger']:
        if o['Label'].startswith('RZSEED|'):continue
        k=key_from_label(o)
        if k[1][:4]<'2020':continue
        if k not in ledger:outside.append(k);continue
        a=physical[k];a[0]+=1;a[1]+=o['VolumeInUnits'];a[2]+=abs(o['EntryPrice']*o['VolumeInUnits']);a[3]+=o['NetProfit'];a[4]+=o['Commissions']
    assert not outside, f'unmapped physical fills {outside[:3]}'
    assert physical.keys()==ledger.keys(), 'missing physical fills'
    for k,b in ledger.items():
        a=physical[k];assert math.isclose(a[3],b['Pnl'],rel_tol=1e-10,abs_tol=.001),(k,a[3],b['Pnl'])
    result={k:{'fills':physical[k][0],'units':physical[k][1],'entry_notional':physical[k][2],'net_pnl':physical[k][3],'commissions':physical[k][4],'reference':b['ReferenceBalance'],'children':b['AcceptedChildren']} for k,b in ledger.items()}
    h=hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
    return s['cfg']['Cost'],result,h

def compare(p,q):
    c,a,h=read(p);d,b,j=read(q);assert c==d
    buckets=collections.defaultdict(list)
    for k in sorted(a.keys()&b.keys()):
        x,y=a[k],b[k];r=y['reference']/x['reference'] if min(x['reference'],y['reference'])>0 else None
        v=y['units']/x['units'];f=y['fills']/x['fills'];n=y['entry_notional']/x['entry_notional'];mean_size=(y['units']/y['fills'])/(x['units']/x['fills'])
        z=(v,f,n,mean_size,v/r if r else None,r)
        for phase in ['ALL','TRAIN2020_2021' if k[1][:4]<'2022' else 'REUSED2022_2026']:buckets[k[0],phase].append(z)
    groups=[]
    for (sym,phase),rows in sorted(buckets.items()):
        v={}
        for i,k in enumerate(['volume_units_ratio','physical_fills_ratio','entry_notional_ratio','mean_units_per_fill_ratio','volume_per_reference_dollar_ratio','reference_balance_ratio']):
            vals=[r[i] for r in rows if r[i] is not None];v[k]=statistics.median(vals) if vals else None
        groups.append({'symbol':sym,'period':phase,'matched':len(rows),**v})
    return {'classification':'Actual physical-fill ledger accounting mapped by exact label ticks; same-symbol volume/notional ratios only. Median per pair, no independent causal attribution, no broker capacity certification. 2022–2026 reused history.','cost':c,'reference_sha256':h,'candidate_sha256':j,'reference_baskets':len(a),'candidate_baskets':len(b),'matched':len(a.keys()&b.keys()),'reference_only':len(a.keys()-b.keys()),'candidate_only':len(b.keys()-a.keys()),'all_basket_pnl_reconciled':True,'groups':groups}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('reference',type=Path);p.add_argument('candidate',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=compare(a.reference,a.candidate)
    with a.out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(r,indent=2))
