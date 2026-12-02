import phase_calendar_mc as m,json,collections,sys
from pathlib import Path
p=sys.argv[1];d=m.extract(p,'Diagnostics');l=m.extract(p,'Ledger');groups=collections.defaultdict(lambda:{'n':0,'pnl':0.,'loss':0.,'profit':0.});start=d['MaxDDPeakAt'];end=d['MaxDDTroughAt']
for a in l:
 if start<=a['Exit']<=end:
  z=groups[(a['Symbol'],a['Origin'])];z['n']+=1;z['pnl']+=a['Pnl'];z['loss']+=min(0,a['Pnl']);z['profit']+=max(0,a['Pnl'])
res={'classification':'realized basket PnL during actual max floating DD interval, not floating mark or causal counterfactual attribution','peak_at':start,'trough_at':end,'recovered_at':d['MaxDDRecoveredAt'],'float_dd_pct':d['MaximumFloatingDDPct'],'groups':[{'symbol':k[0],'origin':k[1],**v} for k,v in groups.items()],'max_simultaneous_positions':d['MaximumSimultaneousPositions'],'max_gross_entry_notional':d['MaximumGrossEntryNotionalUSD'],'stopout_implemented':d['StopOutPolicyImplemented']}
Path(sys.argv[2]).write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2))
