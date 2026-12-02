#!/usr/bin/env python3
"""Read small arrays from a verified receipt without loading the order ledger.
Descriptive diagnostics only; sampled equity marks are not tick-level paths.
"""
import argparse, gzip, json, math, hashlib, statistics
from pathlib import Path
from collections import defaultdict

def small_array(path, key, limit=32*1024*1024):
    marker='"'+key+'":['
    with gzip.open(path,'rt',encoding='utf-8') as f:
        buf=''
        while True:
            chunk=f.read(262144)
            if not chunk: raise ValueError('Missing array '+key)
            buf+=chunk
            i=buf.find(marker)
            if i>=0:
                buf=buf[i+len(marker)-1:]; break
            buf=buf[-len(marker):]
        while len(buf)<limit:
            try:
                result,end=json.JSONDecoder().raw_decode(buf)
                if not isinstance(result,list): raise ValueError(key+' is not an array')
                return result
            except json.JSONDecodeError:
                chunk=f.read(262144)
                if not chunk: raise
                buf+=chunk
        raise ValueError('Array exceeds size limit')

def summarize(path):
    equity=small_array(path,'EquityCurve'); ledger=small_array(path,'Ledger')
    assert equity and ledger
    previous=''; recorded_peak=0; max_dd=0; first_max=None; worst_mark=None; groups=defaultdict(list)
    for point in equity:
        at=point['At']; peak=point['Peak']; eq=point['Equity']; dd=point['DD']
        assert at>=previous and peak+1e-5>=recorded_peak and peak>0 and eq>0
        assert dd+1e-8>=max_dd
        previous=at;recorded_peak=peak
        if dd>max_dd: max_dd=dd;first_max=at
        current=(peak-eq)/peak*100
        row={'at':at,'equity':eq,'balance':point['Balance'],'historical_peak':peak,'sampled_dd_pct':current,'recorded_max_dd_pct':dd}
        if worst_mark is None or current>worst_mark['sampled_dd_pct']: worst_mark=row
        groups[at[:4]].append(row)
    annual=[]
    for year,rows in sorted(groups.items()):
        worst=max(rows,key=lambda p:p['sampled_dd_pct'])
        annual.append({'year':year,'marks':len(rows),'worst_sampled_mark':worst,'marks_dd_ge_20':sum(p['sampled_dd_pct']>=20 for p in rows),'marks_dd_ge_30':sum(p['sampled_dd_pct']>=30 for p in rows),'marks_dd_ge_40':sum(p['sampled_dd_pct']>=40 for p in rows)})
    basket_groups=defaultdict(list)
    for b in ledger:
        if b['Entry'][:4]<'2020': continue
        basket_groups[b['Symbol']].append(b)
    basket_summaries=[]
    for symbol,rows in sorted(basket_groups.items()):
        p=[b['Pnl'] for b in rows];wins=[x for x in p if x>0];losses=[x for x in p if x<0]
        normalized=[b['Pnl']/b['ReferenceBalance']*100 for b in rows if b['ReferenceBalance']>0]
        basket_summaries.append({'symbol':symbol,'baskets':len(p),'winning_baskets':len(wins),'losing_baskets':len(losses),'zero_baskets':len(p)-len(wins)-len(losses),'net_pnl':math.fsum(p),'gross_positive':math.fsum(wins),'gross_negative':math.fsum(losses),'basket_pf':math.fsum(wins)/abs(math.fsum(losses)) if losses else None,'median_reference_balance_return_pct':statistics.median(normalized) if normalized else None,'normalized_baskets':len(normalized),'worst_baskets':sorted(rows,key=lambda b:b['Pnl'])[:3]})
    with open(path,'rb') as f: sha=hashlib.file_digest(f,'sha256').hexdigest()
    return {'classification':'descriptive diagnostics, no causal ablation; sampled marks are not time-weighted or full tick-level; ledger grouping by entry year','receipt_sha256':sha,'marks':len(equity),'recorded_max_dd_pct':max_dd,'first_sample_recording_max_dd':first_max,'worst_sampled_mark':worst_mark,'annual_sampled_drawdown':annual,'growth_baskets_by_symbol':basket_summaries}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('receipt',type=Path);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    result=summarize(args.receipt);args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='annual_sampled_drawdown'},indent=2))
