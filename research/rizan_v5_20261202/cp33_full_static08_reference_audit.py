import pathlib,sys,json,gzip,hashlib,math
import numpy as np
root=pathlib.Path(__file__).resolve().parent
cost=int(sys.argv[1]); out=root/'full_static08_margin40'/f'B{cost}'
p=out/f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz'
assert (out/'exit_code').read_text().strip()=='0'
ref=root/f'CP17_B{cost}'/p.name
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(ref)=={1:'e0965272e6274c5cdd8063a323cda5f26ca2de0349116ae0bc66b8adee596aca',2:'33cb20933c55a22e6a5bd94a6ee455369e56081f8bbba5c2d6719b26b12f8bff'}[cost]
with gzip.open(ref,'rt') as f:d=json.load(f)
cutoff=d['SeedAudit']['GraduatedUtc']; grad=d['SeedAudit']['GraduationBalance']; seed=d['SeedAudit']; base=d['Summary']['EndingBalance']
keys={'OrderLedger':'ClosingTime','EquityCurve':'At','Ledger':'Exit'}
pre={k:[z for z in d[k] if z[t]<cutoff] for k,t in keys.items()}; del d
with gzip.open(p,'rt') as f:d=json.load(f)
s=d['Summary']; dg=d['Diagnostics']; g=json.loads((out/'receipt.json.v5_gate.json').read_text())
assert s['TotalContributions']==100 and not d['CashFlows'] and not d['Errors'] and not d['Open'] and not s['ErrorCount'] and not s['Quarantined'] and not s['AccountingBlock'] and not s['OpenPositions'] and not g['Unresolved']
assert s['cfg']['Cost']==cost and s['cfg']['Leverage']==200 and s['ActualCutoff']=='2026-11-13T03:00:00Z'
parity={k:{'exact':pre[k]==[z for z in d[k] if z[t]<cutoff],'count':len(pre[k])} for k,t in keys.items()}
seed_exact=seed==d['SeedAudit']; seed_handoff_exact=d['SeedAudit']['GraduatedUtc']==cutoff and d['SeedAudit']['GraduationBalance']==grad
print('seed prefix',parity,'seed audit exact',seed_exact,'handoff exact',seed_handoff_exact,flush=True)
ledger=math.fsum(z['NetProfit'] for z in d['OrderLedger']); residual=100+ledger-s['EndingBalance']; assert abs(residual)<max(.01,abs(s['EndingBalance'])*1e-10),residual
v=np.array([z['Equity'] for z in d['EquityCurve']],float)
if v[0]!=100:v=np.r_[100,v]
if v[-1]!=s['EndingEquity']:v=np.r_[v,s['EndingEquity']]
assert len(v)>97 and np.all(np.isfinite(v)) and np.all(v>0)
r=np.diff(np.log(v));n=len(r);mc={}
for block in (12,24,48,96):
 rng=np.random.default_rng(20261202+block); m=math.ceil(n/block); vals=[]
 for _ in range(40):
  ix=(rng.integers(0,n-block+1,size=(100,m))[:,:,None]+np.arange(block)).reshape(100,-1)[:,:n]
  x=np.cumsum(r[ix],axis=1);x=np.c_[np.zeros(len(x)),x];vals.extend((1-np.exp(x-np.maximum.accumulate(x,axis=1))).max(axis=1))
 a=np.array(vals);mc[str(block)]={'paths':4000,'p95':float(np.quantile(a,.95)*100),'breach60':int((a>=.6).sum())};print(block,mc[str(block)],flush=True)
worst=max(z['p95'] for z in mc.values()); growth=sum(z['AcceptedChildren']>0 and z['Entry'][:4]>='2020' for z in d['Ledger']); full=s['AcceptedBaskets']
result={'classification':'SUPPLEMENTARY_FULL_HISTORICAL_DIAGNOSTIC_NOT_PROMOTION','cost':cost,'balance':s['EndingBalance'],'baseline_balance':base,'uplift_pct':100*(s['EndingBalance']/base-1),'dd':s['MaxEquityDDPct'],'mc_worst':worst,'margin':s['MaxObservedMarginPct'],'baskets':full,'baskets_per_month':full/179,'growth_baskets':growth,'growth_baskets_per_month':growth/83,'fills':g['accepted'],'max_positions':dg['MaximumSimultaneousPositions'],'max_gross_notional':dg['MaximumGrossEntryNotionalUSD'],'ledger_residual':residual,'receipt_sha256':sha(p),'seed_prefix':parity,'seed_audit_exact':seed_exact,'seed_handoff_exact':seed_handoff_exact,'handoff_utc':cutoff,'handoff_balance':grad,'new_mc_paths':16000,'mc':mc,'gates':{'dd':s['MaxEquityDDPct']<60,'mc':worst<60,'margin':s['MaxObservedMarginPct']<=50,'overall_frequency':full/179>=15,'growth_frequency':growth/83>=15,'seed_prefix':all(z['exact'] for z in parity.values()) and seed_handoff_exact,'target_3b':s['EndingBalance']>=3e9},'limits':'Historical reused Seed/phase, synthetic M1, no stopout or broker capacity certification, no independent OOS. No promotion.'}
(out/'audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
