#!/usr/bin/env python3
"""Read-only paired ledger diagnosis. Strictly prior *sampled* equity at basket entry.
Not the actual preflight snapshot, nor causal effect, not a trading rule.
"""
import bisect,collections,datetime,gzip,hashlib,json,statistics
from pathlib import Path
import cp33_physical_basket_audit as physical
P=Path(__file__).resolve().parent

def marks(path):
    with gzip.open(path,'rt') as f:r=json.load(f)
    a=[(datetime.datetime.fromisoformat(x['At']),100*(1-x['Equity']/x['Peak'])) for x in r['EquityCurve'] if x['Peak']>0]
    assert all(x[0]<=y[0] for x,y in zip(a,a[1:]))
    return [x[0] for x in a],[x[1] for x in a],r['Summary']['MaxEquityDDPct']

def lookup(m,at):
    i=bisect.bisect_left(m[0],at)-1
    if i<0:return None
    return m[1][i],(at-m[0][i]).total_seconds()/3600

def band(d):return '00-20' if d<20 else '20-30' if d<30 else '30-45' if d<45 else '45+'

def audit(cost):
    p=P/f'runs/CP33_CONTROL_V4_B{cost}/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz'
    q=P/f'runs/CP33_CONTROL_CP17_B{cost}/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz'
    c,a,h=physical.read(p);d,b,j=physical.read(q);assert c==d==cost
    m,n=marks(p),marks(q);groups=collections.defaultdict(list);excluded=0;eligible=0
    for k in sorted(a.keys()&b.keys()):
        if k[0]!='XAUUSD':continue
        x,y=a[k],b[k];assert min(x['reference'],y['reference'],x['units'])>0
        at=datetime.datetime.fromisoformat(k[1]);v,w=lookup(m,at),lookup(n,at)
        eligible+=1
        if v is None or w is None or max(v[1],w[1])>24:excluded+=1;continue
        ratio=(y['units']/y['reference'])/(x['units']/x['reference'])
        period='TRAIN2020_2021' if at.year<2022 else 'REUSED2022_2026'
        for ph in ['ALL',period]:groups[ph,band(w[0])].append((ratio,v[0],w[0],max(v[1],w[1])))
    rows=[{'period':p,'cp17_prior_sample_dd_band_pct':s,'n':len(z),'median_volume_per_ref_dollar_ratio':statistics.median(x[0] for x in z),'median_v4_prior_sample_dd_pct':statistics.median(x[1] for x in z),'median_cp17_prior_sample_dd_pct':statistics.median(x[2] for x in z),'median_max_sample_age_hours':statistics.median(x[3] for x in z)} for (p,s),z in sorted(groups.items())]
    return {'cost':cost,'hashes':[h,j],'matched_xau':eligible,'excluded_missing_or_older_than_24h':excluded,'observed_max_dd_pct':{'V4':m[2],'CP17':n[2]},'rows':rows}
if __name__=='__main__':
    out={'classification':'Descriptive matched physical basket volume/reference dollar using strictly prior sampled instantaneous drawdown, not exact execution DD or causal ablation. No re-sizing or performance simulation. Missing or >24h old sample pairs excluded. Previously used history, not independent OOS.','results':[audit(1),audit(2)]}
    p=P/'runs/CP33_CONTROL_CP17_B1/checkpoints/dd_conditioned_capacity.json'
    with p.open('x') as f:json.dump(out,f,indent=2);f.write('\n')
    print(json.dumps(out,indent=2))
