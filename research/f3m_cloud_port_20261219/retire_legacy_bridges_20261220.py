"""One-time user-authorized retirement of two specific legacy bridges.
Never removes files, changes broker positions, or stops F3M/data services.
"""
import json, os, re, sqlite3, subprocess, time
from pathlib import Path

TARGETS=('rizan-bootstrap125-bridge.service','rizan-v8frozen-bridge.service')
LEGACY_PREFIXES=('rizan-bootstrap125-','rizan-v8frozen-')
KEEP='rizan-f3m-bridge.service'
def run(*args,check=True):
    p=subprocess.run(args,capture_output=True,text=True,timeout=25)
    if check and p.returncode:raise RuntimeError('command failed: '+args[0]+' '+args[1]+' code='+str(p.returncode))
    return p
def state(unit,prop):
    return run('systemctl','show','--value','--property='+prop,unit,check=False).stdout.strip()
def live_connections(unit):
    pid=int(state(unit,'MainPID') or '0')
    if pid<=0:return 0
    tag=re.compile(r'\bpid='+str(pid)+r'\b')
    # Count established inbound sockets on the process's listening ports.
    def endpoints(lines):
        result=[]
        for line in lines.splitlines():
            if not tag.search(line):continue
            # ss with no state column still has queue sizes followed by addresses.
            fields=line.split()
            ips=[v for v in fields if re.search(r':\d+$',v)]
            if ips:result.append(ips[0].rsplit(':',1)[-1])
        return result
    listen=set(endpoints(run('ss','-H','-ltnp').stdout))
    if not listen and state(unit,'ActiveState')=='active':
        raise RuntimeError('cannot safely determine listeners for '+unit)
    return sum(port in listen for port in endpoints(run('ss','-H','-tnp','state','established').stdout))
def protect_f3m():
    if state(KEEP,'ActiveState')!='active':raise RuntimeError('F3M bridge is not active')
    deps=' '.join(state(KEEP,p) for p in ('Requires','Wants','PartOf','BindsTo','Requisite'))
    if any(x in deps for x in TARGETS):raise RuntimeError('F3M depends on legacy bridge')
    db=Path('/var/lib/rizan-f3m-bridge/f3m-portfolios.sqlite3')
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=3) as cx:
        cx.execute('PRAGMA query_only=ON')
        ready=cx.execute("SELECT EXISTS(SELECT 1 FROM f3m_replay_journal WHERE stream='F3M105_Yes_V4' AND json_extract(payload,'$.Kind')='Ready')").fetchone()[0]
        lease=cx.execute("SELECT EXISTS(SELECT 1 FROM bridge_leases WHERE key LIKE 'F3M:%:PORTFOLIO' AND expires_at>?)",(time.time(),)).fetchone()[0]
    if not ready or not lease:raise RuntimeError('current F3M105 active/ready evidence missing')
def snapshot():
    mem={}
    for line in Path('/proc/meminfo').read_text().splitlines():
        name,_,v=line.partition(':')
        if name in ('MemAvailable','MemTotal','SwapFree','SwapTotal'):mem[name]=int(v.split()[0])*1024
    return {'memory_bytes':mem,'f3m_state':state(KEEP,'ActiveState'),'f3m_pid':state(KEEP,'MainPID'),
            'legacy':[{ 'unit':u,'active':state(u,'ActiveState'),'enabled':state(u,'UnitFileState'),'rss_cgroup_bytes':state(u,'MemoryCurrent')} for u in TARGETS]}
if os.geteuid()!=0:raise RuntimeError('root required')
protect_f3m()
before=snapshot()
counts={u:live_connections(u) for u in TARGETS if state(u,'ActiveState')=='active'}
print('F3M_CLEANUP_BEFORE '+json.dumps({'snapshot':before,'legacy_inbound_connections':counts}),flush=True)
# A live client could be managing a position. Do not interrupt it even if
# the other services were expected to be retired.
if any(counts.values()):
    print('F3M_CLEANUP_BLOCKED_ACTIVE_LEGACY_CLIENTS',flush=True)
    raise SystemExit(2)
timers=[]
for line in run('systemctl','list-unit-files','--type=timer','--no-legend','--no-pager').stdout.splitlines():
    words=line.split()
    if words and words[0].endswith('.timer') and words[0].startswith(LEGACY_PREFIXES):
        timers.append(words[0])
# Check timer dependencies and current state, then stop and disable.
for unit in sorted(set(timers)):
    if state(unit,'ActiveState') in ('active','activating'):run('systemctl','stop',unit)
    if state(unit,'UnitFileState') in ('enabled','enabled-runtime','linked','linked-runtime'):run('systemctl','disable',unit)
# Stop any old auxiliary services that were activated by those timers.
for unit in sorted(set(u[:-6]+'.service' for u in timers)):
    if unit not in TARGETS and state(unit,'ActiveState') in ('active','activating'):run('systemctl','stop',unit)
for unit in TARGETS:
    if state(unit,'ActiveState')=='active':
        if live_connections(unit):raise RuntimeError('legacy client connected during cleanup: '+unit)
        run('systemctl','stop',unit)
    if state(unit,'UnitFileState') in ('enabled','enabled-runtime','linked','linked-runtime'):run('systemctl','disable',unit)
protect_f3m()
after=snapshot()
if after['f3m_pid']!=before['f3m_pid']:raise RuntimeError('F3M PID unexpectedly changed')
if any(x['active'] not in ('inactive','failed') for x in after['legacy']):raise RuntimeError('legacy bridge not stopped')
print('F3M_CLEANUP_AFTER '+json.dumps({'snapshot':after,'retired_timers':[{ 'unit':u,'active':state(u,'ActiveState'),'enabled':state(u,'UnitFileState')} for u in sorted(set(timers))],'f3m_pid_unchanged':True,'broker_orders':0,'files_deleted':0}),flush=True)
