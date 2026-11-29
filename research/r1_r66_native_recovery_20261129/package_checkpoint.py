"""Package private research deliverable with all completed native receipts, sources and seed tapes; no raw prices."""
from pathlib import Path
import json,gzip,zipfile,hashlib,time,os
P=Path(__file__).resolve().parent;out=P.parent/'RIZAN_NATIVE_REPLAY_CHECKPOINT_20261129.zip';tmp=out.with_suffix('.tmp')
v=json.loads((P/'native_results_verified.json').read_text());full=[x for x in v['results'] if x['period_complete']];phase=[x for x in v['results'] if not x['period_complete']];best=max(full,key=lambda x:x['summary']['EndingBalance']);passed=[x for x in full if x['target_pass']];prefix=json.loads((P/'native_prefix_audit_result.json').read_text())
compact=[]
for x in v['results']:
 s=x['summary'];compact.append(dict(file=x['file'],sha256=x['sha256'],profile=s['cfg']['Name'],cost=s['cfg']['Cost'],cutoff=s['ActualCutoff'],balance=s['EndingBalance'],floating_dd_pct=s['MaxEquityDDPct'],filled_baskets=x['filled_baskets'],mean_month=x['monthly_mean'],orders=s['Orders'],pf=s['PF'],max_margin_pct=s['MaxObservedMarginPct'],ledger_residual=x['ledger_residual'],target_pass=x['target_pass']))
status=dict(state='RESEARCH_NOT_PROMOTED',utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),full=len(full),phase_a=len(phase),prefix_native=1,prefix_exact=prefix['exact_match'],target_pass_count=len(passed),best_normal=max([x for x in compact if x['cutoff']=='2026-11-13T03:00:00Z' and x['cost']==1],key=lambda x:x['balance']),receipt_summary=compact,baseline_reference={'balance':1662133293.08,'floating_dd_pct':56.67,'filled_baskets':1047,'not_replayed_this_turn':True},source_note='Recovered V8-based native engine, not exact R66 original. Original R66 phase A source and ledger missing. No LIVE changes.',limitations=['Synthetic intrabar M1, not broker ticks','Modelled cost multiplier does not widen historical spread','No independent OOS','MC closed daily cash returns not actual native floating DD','Research parameter selections are partly post-hoc; no deposit/reset in verified runs'])
(P/'CHECKPOINT_NATIVE_FINAL.json').write_text(json.dumps(status,indent=2));(P/'native_results_summary.json').write_text(json.dumps({**v,'results':[{k:w for k,w in x.items() if k!='ledger'} for x in v['results']]},indent=2))
files=set(P.glob('*.py'))|set(P.glob('*.sh'))|set(P.glob('*.json'))|set(P.glob('*.md'))|set(P.glob('*.log'))|set(P.glob('*.txt'))|set(P.glob('mtm_ledger_*.npy'))
files|=set((P/'native_runs').rglob('profiles.json'))|set((P/'native_runs').rglob('input_manifest.json'))|set((P/'native_runs').rglob('run.log'))|set((P/'native_runs').rglob('results.json'))|set((P/'native_runs').rglob('results.json.metrics.json'))|set((P/'native_runs').rglob('fresh_*_tape.json'))
# Only receipts that completed and passed accounting audit, plus native prefix evidence.
files|={P/x['file'] for x in v['results']};files|={P/'native_runs/prefix2020/isolated/NATIVE_PREFIX2020_R8_B_cost1.json.gz'}
files|={P/'native_inputs/restoration_audit.json',P/'native_build/offline-build/SHA256SUMS'}
# Include the used seed tape bytes, not all private price data.
for f in (P/'native_runs').rglob('profiles.json'):
 for x in json.loads(f.read_text()):
  s=x.get('Seed');
  if s:
   for i in range(3):
    if [7,1,2,4,3,6][s['Universe']]&(1<<i):
     f2=f'base{s["Base"]}_symbol{i}.bin';files|={P/'native_seed'/f2,P/'native_seed/late'/f2}
files|=set((P/'native_runs/prefix2020/seed').glob('*.bin'))
files={x for x in files if x.is_file()}
with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5,allowZip64=True) as z:
 manifest={}
 for f in sorted(files):
  name=str(f.relative_to(P));z.write(f,name)
  with f.open('rb') as s:manifest[name]={'sha256':hashlib.file_digest(s,'sha256').hexdigest(),'bytes':f.stat().st_size}
 z.writestr('ARCHIVE_SHA256.json',json.dumps(manifest,indent=2))
os.replace(tmp,out)
with zipfile.ZipFile(out) as z:assert z.testzip() is None
print('ZIP',out,out.stat().st_size,'files',len(files),'full',len(full),'phase',len(phase),flush=True)
