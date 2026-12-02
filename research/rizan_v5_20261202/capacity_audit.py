"""Observed order-ledger concurrency audit; NOT a constrained counterfactual replay."""
import gzip,json,zipfile,hashlib,sys,heapq
from collections import Counter
from pathlib import Path
def audit(z,n):
    with z.open(n) as f,gzip.GzipFile(fileobj=f) as g:j=json.load(g)
    orders=j['OrderLedger'];s=j['Summary'];active=[];peak=0;entries_at_cap=0;by_symbol=Counter();by_year=Counter();symbol_peaks=Counter();active_symbols=Counter();max_batch=Counter();tie=0
    for idx,x in sorted(enumerate(orders),key=lambda p:(p[1]['EntryTime'],p[0])):
        at=x['EntryTime'];close=x['ClosingTime'];sym=x['SymbolName'];assert close>=at
        while active and active[0][0]<=at:
            c,_,sy=heapq.heappop(active);active_symbols[sy]-=1
        if len(active)>=10:entries_at_cap+=1;by_symbol[sym]+=1;by_year[at[:4]]+=1
        if close==at:tie+=1;continue
        heapq.heappush(active,(close,idx,sym));active_symbols[sym]+=1
        peak=max(peak,len(active));symbol_peaks[sym]=max(symbol_peaks[sym],active_symbols[sym]);max_batch[at[:4]]=max(max_batch[at[:4]],len(active))
    months=(2026-2012)*12+11
    return dict(case=n,orders=len(orders),ledger_interval_peak=peak,simulator_peak=j['Diagnostics']['MaximumSimultaneousPositions'],entries_observed_at_or_above_10=entries_at_cap,pct_entries_at_cap=100*entries_at_cap/len(orders),by_symbol=dict(by_symbol),by_year=dict(by_year),peak_per_year=dict(max_batch),peak_per_symbol=dict(symbol_peaks),same_timestamp_zero_duration=tie,baskets=s['Baskets'],calendar_months=months,baskets_per_calendar_month=s['Baskets']/months,maximum_gross_entry_notional=j['Diagnostics']['MaximumGrossEntryNotionalUSD'],real_ticks=s['RealTicks'],stopout=j['Diagnostics']['StopOutPolicyImplemented'])
if __name__=='__main__':
 p=Path(sys.argv[1]);out=Path(sys.argv[2]);h=hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
 with zipfile.ZipFile(p) as z:
    names=[f'runs/integrated_adaptive_b{i}/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{i}.json.gz' for i in [1,2]]
    result={'classification':'Observed ledger interval concurrency with exits before same-time entries. Does not model rejected orders, replacement opportunities, or new balance. Not a capacity-constrained replay.','source_sha256':h,'results':[audit(z,n) for n in names]}
 out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
