#!/usr/bin/env python3
"""Exact entry timestamp + instrument pairing. Descriptive, not causal.
Unpaired/ambiguous keys are reported, never heuristically matched.
"""
import argparse, gzip, json, math, statistics, hashlib
from collections import defaultdict, Counter
from pathlib import Path
from cp33_drawdown_diagnostic import small_array

def small_object(p,key,limit=4*1024*1024):
    marker='"'+key+'":{'
    with gzip.open(p,'rt',encoding='utf-8') as f:
        buf=''
        while True:
            chunk=f.read(262144)
            if not chunk: raise ValueError('Missing object '+key)
            buf+=chunk;i=buf.find(marker)
            if i>=0:buf=buf[i+len(marker)-1:];break
            buf=buf[-len(marker):]
        while len(buf)<limit:
            try:return json.JSONDecoder().raw_decode(buf)[0]
            except json.JSONDecodeError:
                chunk=f.read(262144)
                if not chunk:raise
                buf+=chunk
        raise ValueError('Object exceeds size limit')

def load(p):
    s=small_object(p,'Summary');assert s['ActualCutoff']=='2026-11-13T03:00:00Z' and s['TotalContributions']==100 and not s['ErrorCount'] and not s['OpenPositions'] and not s['Quarantined']
    cfg=s['cfg'];assert cfg['Leverage']==200 and all(cfg[k] for k in ('Xau','Eur','Btc')) and not cfg['Adverse'] and not cfg['Bypass']
    l=small_array(p,'Ledger');assert len(l)==s['Baskets'];assert all(x['Entry']<=x['Exit'] and math.isfinite(x['Pnl']) for x in l)
    with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
    return s,l,h

def group(l):
    d=defaultdict(list)
    for b in l:
        if b['AcceptedChildren']>0:d[(b['Symbol'],b['Entry'])].append(b)
    return d

def compare(a,b):
    ag=group(a);bg=group(b);out=[]
    for sym in sorted({k[0] for k in ag.keys()|bg.keys()}):
      for phase in ('pre2020','2020onward'):
        keys={k for k in ag.keys()|bg.keys() if k[0]==sym and ((k[1][:4]>='2020')==(phase=='2020onward'))}
        both=[];only_a=[];only_b=[];amb=[]
        for k in sorted(keys):
            x=ag.get(k,[]);y=bg.get(k,[])
            if len(x)>1 or len(y)>1:amb.append((x,y))
            elif x and y:both.append((x[0],y[0]))
            elif x:only_a.extend(x)
            elif y:only_b.extend(y)
        ref_ratios=[y['ReferenceBalance']/x['ReferenceBalance'] for x,y in both if x['ReferenceBalance']>0 and y['ReferenceBalance']>0]
        child_ratios=[y['AcceptedChildren']/x['AcceptedChildren'] for x,y in both]
        normalized_delta=[100*(y['Pnl']/y['ReferenceBalance']-x['Pnl']/x['ReferenceBalance']) for x,y in both if x['ReferenceBalance']>0 and y['ReferenceBalance']>0]
        ap=math.fsum(x['Pnl'] for x,y in both);bp=math.fsum(y['Pnl'] for x,y in both)
        oa=math.fsum(x['Pnl'] for x in only_a);ob=math.fsum(y['Pnl'] for y in only_b)
        aa=math.fsum(x['Pnl'] for xs,ys in amb for x in xs);ab=math.fsum(y['Pnl'] for xs,ys in amb for y in ys)
        out.append({'symbol':sym,'phase':phase,'matched':len(both),'reference_only':len(only_a),'candidate_only':len(only_b),'ambiguous_keys':len(amb),'ambiguous_ref_baskets':sum(len(x) for x,y in amb),'ambiguous_candidate_baskets':sum(len(y) for x,y in amb),'same_exit':sum(x['Exit']==y['Exit'] for x,y in both),'same_origin_label':sum(x['Origin']==y['Origin'] for x,y in both),'matched_reference_pnl':ap,'matched_candidate_pnl':bp,'reference_only_pnl':oa,'candidate_only_pnl':ob,'ambiguous_reference_pnl':aa,'ambiguous_candidate_pnl':ab,'accounting_pnl_delta':bp-ap+ob-oa+ab-aa,'median_reference_balance_ratio':statistics.median(ref_ratios) if ref_ratios else None,'median_accepted_children_ratio':statistics.median(child_ratios) if child_ratios else None,'median_normalized_pnl_delta_pp':statistics.median(normalized_delta) if normalized_delta else None,'reference_balance_available_pairs':len(ref_ratios)})
    assert sum(r['matched']+r['reference_only']+r['ambiguous_ref_baskets'] for r in out)==sum(len(x) for x in ag.values())
    assert sum(r['matched']+r['candidate_only']+r['ambiguous_candidate_baskets'] for r in out)==sum(len(x) for x in bg.values())
    assert math.isclose(math.fsum(r['accounting_pnl_delta'] for r in out),math.fsum(x['Pnl'] for x in b if x['AcceptedChildren']>0)-math.fsum(x['Pnl'] for x in a if x['AcceptedChildren']>0),rel_tol=1e-10,abs_tol=.001)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('reference',type=Path);p.add_argument('candidate',type=Path);p.add_argument('--output',type=Path,required=True);args=p.parse_args();s,a,h=load(args.reference);t,b,i=load(args.candidate);o={'classification':'exact timestamp/symbol descriptive basket matching; virtual-child ratio requires comparable geometry; origin labels may lack legacy attribution; no causal effect; cross-cost allowed but not isolation of economic mechanism','reference_sha256':h,'candidate_sha256':i,'reference_cost':s['cfg']['Cost'],'candidate_cost':t['cfg']['Cost'],'groups':compare(a,b)}
    with args.output.open('x') as f:json.dump(o,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(o,indent=2))
