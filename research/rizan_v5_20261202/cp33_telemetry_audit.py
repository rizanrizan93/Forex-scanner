#!/usr/bin/env python3
"""Read CP33 read-only gate telemetry after a verified full native control.
Counts are calls, not unique signals or causal risk contributions.
Keep exact binding masks mutually exclusive; separate preflight/admission.
"""
import argparse,json,math,hashlib,re
from collections import defaultdict
from pathlib import Path
from cp33_matched_basket_audit import small_object

STAGES={'PREFLIGHT','ADMIT'}
SYMBOLS={'XAUUSD','EURUSD','BTCUSD'}
BANDS={'DD00_20','DD20_30','DD30_45','DD45_PLUS'}
FIELDS=('Calls','Blocked','Reduced','RequestedUnits','ApprovedUnits')

def require(condition,reason):
    if not condition: raise ValueError(reason)

def summarize(t):
    require(t.get('cp33Trace') is True,'telemetry disabled')
    env=t['cp33Envelope']; adm=t['cp33Admission'];require(env and adm,'empty telemetry')
    agg=defaultdict(lambda:dict.fromkeys(FIELDS,0));masks=defaultdict(lambda:dict.fromkeys(FIELDS,0));months=defaultdict(lambda:dict.fromkeys(FIELDS,0));adm_groups=defaultdict(lambda:defaultdict(int))
    for key,v in env.items():
        stage,symbol,month,band,mask=key.split('|');require(stage in STAGES and symbol in SYMBOLS and band in BANDS and re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])',month) and bool(mask),'invalid envelope key')
        require(all(isinstance(v[k],int) and v[k]>=0 for k in FIELDS[:3]),'invalid counts')
        require(v['Calls']>=v['Blocked']+v['Reduced'],'overlapping block/reduction counters')
        require(all(isinstance(v[k],(int,float)) and math.isfinite(v[k]) and v[k]>=0 for k in FIELDS[3:]),'invalid volume')
        require(v['ApprovedUnits']<=v['RequestedUnits']+max(1e-5,v['RequestedUnits']*1e-10),'approved exceeds requested')
        for group in (agg[(stage,symbol,band)],masks[(stage,symbol,band,mask)],months[(stage,symbol,month)]):
            for f in FIELDS:group[f]+=v[f]
    for key,v in adm.items():
        parts=key.split('|');require(len(parts)==4,'unexpected admission key '+key)
        symbol,month,phase,reason=parts;require(symbol in SYMBOLS and phase in {'SEED','GROWTH'} and re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])',month) and reason and isinstance(v,int) and v>=0,'invalid admission row')
        adm_groups[(symbol,phase)][reason]+=v
    def record(keys,d):
        return [dict(zip(keys,k),**v,affected_calls=v['Blocked']+v['Reduced'],approved_unit_ratio=v['ApprovedUnits']/v['RequestedUnits'] if v['RequestedUnits'] else None) for k,v in sorted(d.items())]
    return {'envelope_by_stage_symbol_dd':record(('stage','symbol','drawdown_band'),agg),'exclusive_binding_masks':record(('stage','symbol','drawdown_band','binding_mask'),masks),'envelope_by_stage_symbol_month':record(('stage','symbol','month'),months),'admission_counts':[{'symbol':k[0],'phase':k[1],'counts':dict(v)} for k,v in sorted(adm_groups.items())]}

def fixture():
    t={'cp33Trace':True,'cp33Envelope':{'PREFLIGHT|XAUUSD|2020-02|DD30_45|SYMBOL_RISK+MARGIN':{'Calls':3,'Blocked':1,'Reduced':2,'RequestedUnits':600,'ApprovedUnits':150},'PREFLIGHT|XAUUSD|2020-02|DD30_45|SYMBOL_RISK':{'Calls':2,'Blocked':0,'Reduced':1,'RequestedUnits':200,'ApprovedUnits':150},'ADMIT|EURUSD|2020-02|DD00_20|DESIRED_OR_STEP':{'Calls':1,'Blocked':0,'Reduced':0,'RequestedUnits':1000,'ApprovedUnits':1000}},'cp33Admission':{'XAUUSD|2020-02|GROWTH|ATTEMPT':3,'XAUUSD|2020-02|GROWTH|ADMITTED':2,'XAUUSD|2020-02|GROWTH|VISIBLE_FILL':2,'XAUUSD|2020-02|GROWTH|MARGIN':1}}
    r=summarize(t);p=next(x for x in r['envelope_by_stage_symbol_dd'] if x['symbol']=='XAUUSD');assert p['Calls']==5 and p['affected_calls']==4 and p['approved_unit_ratio']==.375;assert sum(x['Calls'] for x in r['exclusive_binding_masks'])==6
    tests=2
    for field,value in [('Blocked',4),('ApprovedUnits',601),('Calls',-1)]:
        f=json.loads(json.dumps(t));f['cp33Envelope']['PREFLIGHT|XAUUSD|2020-02|DD30_45|SYMBOL_RISK+MARGIN'][field]=value
        try:summarize(f)
        except ValueError:tests+=1
        else:raise AssertionError('accepted invalid fixture')
    print('PASS telemetry audit fixture',tests,'assertions; not actual historical telemetry')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--selftest',action='store_true');p.add_argument('--receipt',type=Path);p.add_argument('--telemetry',type=Path);p.add_argument('--expected-receipt-sha');p.add_argument('--output',type=Path);a=p.parse_args()
    if a.selftest:fixture();raise SystemExit
    require(a.receipt and a.telemetry and a.expected_receipt_sha and a.output,'receipt/telemetry/expected hash/output required')
    h=hashlib.file_digest(a.receipt.open('rb'),'sha256').hexdigest();require(h==a.expected_receipt_sha,'receipt hash not equal to pinned control')
    s=small_object(a.receipt,'Summary');require(s['ActualCutoff']=='2026-11-13T03:00:00Z' and s['TotalContributions']==100 and not s['ErrorCount'] and not s['OpenPositions'] and not s['Quarantined'],'invalid terminal receipt')
    r=summarize(json.loads(a.telemetry.read_text()));r.update({'classification':'historical telemetry calls, not unique signals or causal attribution; units never summed across symbols; masks mutually exclusive','receipt_sha256':h,'telemetry_sha256':hashlib.file_digest(a.telemetry.open('rb'),'sha256').hexdigest(),'cost':s['cfg']['Cost']})
    with a.output.open('x') as f:json.dump(r,f,indent=2,allow_nan=False);f.write('\n')
