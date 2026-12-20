"""Upgrade only the isolated F3M bridge. Roll back code/env on health failure."""
import asyncio
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT=Path('/opt/rizan-f3m')
ENV=Path('/etc/rizan/f3m-bridge.env')
UNIT='rizan-f3m-bridge.service'
BRIDGE='research/f3m_a9/portfolio_bridge'
FILES=['cbot_bridge/server.py','cbot_bridge/timestamps.py','cbot_bridge/feeds.py','cbot_bridge/treasury.py',
       'research/f3m_cloud_port_20261219/archived_admission_mask.json.gz','research/f3m_cloud_port_20261219/initial_admission_tail.json.gz',
       'research/f3m_cloud_port_20261219/price_cache.py',
       f'{BRIDGE}/server.py',f'{BRIDGE}/journal.py',f'{BRIDGE}/history_admission.py',f'{BRIDGE}/check_wss.py']

def run(*args):
    subprocess.run(args,check=True,timeout=180)

async def health(python):
    # Run with the installed venv; no portfolio token or broker operation.
    code="import asyncio; from research.f3m_a9.portfolio_bridge.check_wss import check_route; asyncio.run(check_route('ws://127.0.0.1:25353/f3m/portfolio',test_loopback=True))"
    process=await asyncio.create_subprocess_exec(str(python),'-c',code,cwd=ROOT)
    return await asyncio.wait_for(process.wait(),15)==0

def main(source):
    if os.geteuid()!=0 or not ROOT.is_dir():raise RuntimeError('ISOLATED_BRIDGE_PREREQUISITE_MISSING')
    verifiers=json.loads((source/'research/f3m_cloud_port_20261219/private_session_verifiers.json').read_text())
    if set(verifiers)!={'token_sha256','account_binding'} or not all(re.fullmatch('[a-f0-9]{64}',v) for v in verifiers.values()):
        raise ValueError('AUTH_VERIFIERS_INVALID')
    backup=Path('/var/backups/rizan-f3m-release')/str(time.time_ns())
    backup.mkdir(parents=True,mode=0o700)
    existed={}
    for name in FILES:
        current=ROOT/name
        if current.is_symlink() or (source/name).is_symlink():raise ValueError('SOURCE_SYMLINK_REFUSED')
        existed[name]=current.exists()
        if current.exists():
            saved=backup/name;saved.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(current,saved)
    old_env=ENV.read_bytes() if ENV.exists() else None
    if old_env is not None:(backup/'bridge.env').write_bytes(old_env);(backup/'bridge.env').chmod(0o600)
    python=ROOT/'.venv/bin/python'
    run(str(python),'-m','pip','install','--disable-pip-version-check','websockets==15.0.1','pandas==2.2.3','icalendar==6.3.2')
    try:
        for name in FILES:
            target=ROOT/name;target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source/name,target);target.chmod(0o644)
        ENV.parent.mkdir(parents=True,exist_ok=True)
        content=('F3M_BRIDGE_HEALTH_ONLY=0\nF3M_BRIDGE_TOKEN=\nF3M_BRIDGE_ACCOUNTS=\n'
                 +'F3M_BRIDGE_TOKEN_SHA256='+verifiers['token_sha256']+'\n'
                 +'F3M_BRIDGE_ACCOUNT_BINDING='+verifiers['account_binding']+'\n')
        fd=os.open(ENV,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
        with os.fdopen(fd,'w') as output:output.write(content);output.flush();os.fsync(output.fileno())
        ENV.chmod(0o600)
        run('systemctl','restart',UNIT)
        for attempt in range(8):
            try:
                if asyncio.run(health(python)):break
            except (OSError,TimeoutError):pass
            time.sleep(1)
        else:raise RuntimeError('ISOLATED_F3M_HEALTH_FAILED')
        print('F3M_PRIVATE_BRIDGE_DEPLOYED; broker_execution_authority=NONE; rollback_backup='+str(backup))
    except BaseException:
        for name in FILES:
            if existed[name]:shutil.copyfile(backup/name,ROOT/name)
            else:(ROOT/name).unlink(missing_ok=True)
        if old_env is None:ENV.unlink(missing_ok=True)
        else:ENV.write_bytes(old_env);ENV.chmod(0o600)
        run('systemctl','restart',UNIT)
        raise

if __name__=='__main__':main(Path(sys.argv[1]).resolve())
