"""Local offline checkpoint watcher; no broker, network or deployment access."""
import json,time,subprocess,sys,os
from pathlib import Path
root=Path(sys.argv[1]).resolve();data=Path(sys.argv[2]).resolve();runner=root/'grid-audit-runner/F3mPortTests.dll';dotnet=root/'toolchain/sdk/dotnet'
seen=None;retried={2017};retry=None
while True:
    completed=[];failed=set();statuses=[]
    for name in ('rolling-matrix','rolling-extra','rolling-extra-2','rolling-grid'):
        p=root/name/'progress.json'
        if p.exists():
            try:status=json.loads(p.read_text())
            except json.JSONDecodeError:continue
            statuses.extend((name,x['year'],x['status']) for x in status)
            failed.update(x['year'] for x in status if x['status']=='failed')
    for y in range(2012,2027):
        dirs=[root/'canonical-2026'] if y==2026 else [root/n/str(y) for n in ('rolling-matrix','rolling-extra','rolling-extra-2','rolling-grid')]
        if any(len(list(p.glob('F3M106-*.json')))==4 and (p/'selector-evidence.json').exists() for p in dirs):completed.append(y)
    signature=(tuple(completed),tuple(sorted(statuses)))
    if signature!=seen:
        print('CHECKPOINT',json.dumps({'completed_years':completed,'canonical_arms':len(completed)*4,'failed_not_completed':sorted(failed-set(completed)),'statuses':statuses}),flush=True)
        # Generate fresh independent aggregate on each milestone. Atomic rename prevents partial report reading.
        tmp=root/'F3M106_ROLLING_FUNDING_REPORT.tmp.json';dest=root/'F3M106_ROLLING_FUNDING_REPORT.json'
        cmd=[sys.executable,str(root/'summarize_rolling.py'),'--root',str(root),'--out',str(tmp),'--inputs',str(data/'A4_INPUT_VERIFIED.json'),'--stopout','20']
        if subprocess.run(cmd).returncode==0:tmp.replace(dest)
        seen=signature
    if len(completed)==15:break
    if retry is not None and retry.poll() is not None:retry=None
    # At most one further extra diagnostic retry at once, only failed missing windows. 2017 already launched independently.
    pending=sorted(failed-set(completed)-retried)
    if pending and retry is None:
        y=pending[0];retried.add(y)
        log=(root/f'grid-retry-{y}.log').open('w')
        retry=subprocess.Popen([sys.executable,str(root/'run_rolling_matrix.py'),'--runner',str(runner),'--dotnet',str(dotnet),'--data',str(data),'--output',str(root/'rolling-grid'),'--workers','1','--years',str(y)],stdout=log,stderr=subprocess.STDOUT);log.close()
        print('GRID_RETRY',y,flush=True)
    if len(completed)+len(failed-set(completed))==15 and retry is None and failed-set(completed)<=retried:
        print('All original windows accounted for; unresolved diagnostic failures require review',flush=True);break
    time.sleep(30)
