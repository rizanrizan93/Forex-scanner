#!/usr/bin/env python3
"""Same-cost matched basket intensity; descriptive, not causal attribution."""
import argparse,bisect,json,math,statistics,hashlib
from collections import defaultdict
from pathlib import Path
from cp33_matched_basket_audit import load,group
from cp33_drawdown_diagnostic import small_array

def quantile(v,p):
    if not v:return None
    a=sorted(v);i=(len(a)-1)*p;k=int(i);return a[k]+(a[min(k+1,len(a)-1)]-a[k])*(i-k)

def audit(ref,cand):
    rs,rl,rh=load(ref);cs,cl,ch=load(cand);assert rs['cfg']['Cost']==cs['cfg']['Cost']
    a=group(rl);b=group(cl);marks=small_array(cand,'EquityCurve');times=[x['At'] for x in marks];assert times==sorted(times)
    rows=defaultdict(list);ambiguous=0;missing=0
    for k in sorted(a.keys()&b.keys()):
        if k[1][:4]<'2020':continue
        if len(a[k])!=1 or len(b[k])!=1:ambiguous+=1;continue
        x,y=a[k][0],b[k][0]
        if min(x['ReferenceBalance'],y['ReferenceBalance'],x['AcceptedChildren'],y['AcceptedChildren'])<=0:missing+=1;continue
        r=y['ReferenceBalance']/x['ReferenceBalance'];c=y['AcceptedChildren']/x['AcceptedChildren'];intensity=c/r
        z=bisect.bisect_left(times,k[1])-1;assert z>=0 and times[z]<k[1]
        m=marks[z];dd=100*(1-m['Equity']/m['Peak'])
        band='DD00_20' if dd<20 else 'DD20_30' if dd<30 else 'DD30_PLUS'
        row={'at':k[1],'capital_ratio':r,'children_ratio':c,'children_per_reference_dollar_ratio':intensity,'previous_sample_dd_pct':dd,'previous_sample_at':times[z],'pnl_ref':x['Pnl'],'pnl_candidate':y['Pnl']}
        for bucket in ('ALL',band,'TRAIN2020_2021' if k[1][:4]<'2022' else 'REUSED2022_2026'):
            rows[k[0],bucket].append(row)
    out=[]
    for (sym,bucket),z in sorted(rows.items()):
        v=[x['children_per_reference_dollar_ratio'] for x in z]
        out.append({'symbol':sym,'bucket':bucket,'matched':len(z),'median_capital_ratio':statistics.median(x['capital_ratio'] for x in z),'median_children_ratio':statistics.median(x['children_ratio'] for x in z),'median_intensity_ratio':statistics.median(v),'intensity_p10':quantile(v,.1),'intensity_p90':quantile(v,.9),'below_one':sum(x<1 for x in v)})
    return {'classification':'descriptive matched virtual-child per reference balance, not real notional or causal factor attribution. DD bucket uses last strictly earlier sampled mark, not exact admission DD. Reused periods not independent validation. BTC zero reference balance excluded. Same symbol/profile needed for interpretation.','cost':rs['cfg']['Cost'],'reference_sha256':rh,'candidate_sha256':ch,'excluded_ambiguous':ambiguous,'excluded_no_reference_balance':missing,'groups':out}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('reference',type=Path);p.add_argument('candidate',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();d=audit(a.reference,a.candidate)
    with a.out.open('x') as f:json.dump(d,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(d,indent=2))
