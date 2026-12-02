#!/usr/bin/env python3
"""Validate complete gate-off Native V5 against fresh pinned V4 raw receipt."""
import argparse,gzip,hashlib,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PIN={1:'cd811f1eb142e6afdefad23b64df867cc5489a88a8df618a90aae9e79f0e6135',2:'98bd8509676efffa374c3658c5513abe6aa4a343c06919251431c8f16543088b'}
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def require(v,msg):
    if not v:raise ValueError(msg)
def monthly(p):return [x for x in p.read_text().splitlines() if x.startswith('MONTH ')]
def audit(cost):
    v=ROOT/f'runs/CP33_CONTROL_V4_B{cost}';d=ROOT/f'runs/CP33_CONTROL_V5_OFF_B{cost}';name=f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz';a=v/name;b=d/name
    require((v/'exit_code').read_text().strip()==(d/'exit_code').read_text().strip()=='0','nonterminal runtime')
    require(digest(a)==digest(b)==PIN[cost],'terminal SHA256 mismatch')
    with a.open('rb') as x,b.open('rb') as y:
        while True:
            u,w=x.read(1024*1024),y.read(1024*1024);require(u==w,'raw byte mismatch')
            if not u:break
    m,n=monthly(v/'native.log'),monthly(d/'native.log');require(m==n and len(n)==179,'monthly parity')
    require(not (d/'receipt.json.v5_gate.json').exists(),'unexpected V5 gate sidecar')
    with gzip.open(b,'rt') as f:j=json.load(f)
    s=j['Summary'];c=s['cfg'];require(c['Cost']==cost and c['LastYear']==2026 and c['Leverage']==200 and s['ActualCutoff']=='2026-11-13T03:00:00Z','bad control config/cutoff')
    require(s['TotalContributions']==100 and not j['CashFlows'] and not j['Errors'] and not j['Open'] and not s['ErrorCount'] and not s['OpenPositions'] and not s['Quarantined'] and not s['AccountingBlock'] and s['ClockMonotonic'],'bad terminal state')
    ledger=100+math.fsum(x['NetProfit'] for x in j['OrderLedger'])-s['EndingBalance'];require(abs(ledger)<max(.01,s['EndingBalance']*1e-10),'ledger mismatch')
    out={'classification':'Fresh pinned V5 native with V5 gate disabled; exact V4 economic/raw receipt parity, not a new risk-qualified candidate. No new Monte Carlo; equity series byte-identical to already audited V4.', 'cost':cost,'cutoff':s['ActualCutoff'],'receipt_sha256':digest(b),'reference_sha256':digest(a),'raw_byte_equal':True,'monthly_marks_exact':len(n),'native_log_sha256':digest(d/'native.log'),'balance':s['EndingBalance'],'dd':s['MaxEquityDDPct'],'margin':s['MaxObservedMarginPct'],'baskets':s['AcceptedBaskets'],'orders':s['Orders'],'filled_orders':len(j['OrderLedger']),'max_positions':j['Diagnostics']['MaximumSimultaneousPositions'],'ledger_residual':ledger,'gate_sidecar_absent':True,'new_mc_paths':0}
    with (d/'gateoff_audit.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cost',type=int,choices=[1,2]);a=p.parse_args();print(json.dumps(audit(a.cost),indent=2))
