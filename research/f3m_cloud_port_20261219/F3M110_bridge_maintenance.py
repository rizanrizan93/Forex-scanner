"""Owner-approved F3M110 sidecar maintenance. No broker operations or journal rewriting."""
import base64
import hashlib
import shutil
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import tempfile
import time

UNIT = "rizan-f3m-bridge.service"
ROOT = Path("/opt/rizan-f3m")
MODULE = ROOT / "research/f3m_a9/portfolio_bridge/server.py"
JOURNAL = MODULE.with_name("journal.py")
SIDECAR = MODULE.with_name("checkpoint_store.py")
DB = Path("/var/lib/rizan-f3m-bridge/f3m-portfolios.sqlite3")
STREAM = "F3M106_Yes_V4"
OLD_BLOB = "157296a25ddbe47411f3e4d578231f7f1d6417ba"
JOURNAL_BLOB = "9fa42443148279913be3722e23f048a804d3e815"
SERVER_SHA256 = "024d0e726f1d0887e8aaaa7e13d4ba4423596a81d307f6d10053caa46c524623"
SIDECAR_SHA256 = "4d99fa9470fc2cd2d576ea12903717ef9f90920dc689694a7443e7533a16f973"

def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def available_mib():
    with open("/proc/meminfo",encoding="ascii") as f:
        for line in f:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1])//1024
    raise RuntimeError("RAM_UNVERIFIED")

def verified_payload():
    # Supplied by the checked-out, pinned candidate workflow. No credentials.
    server=base64.b64decode(F3M110_SERVER_B64,validate=True)
    sidecar=base64.b64decode(F3M110_SIDECAR_B64,validate=True)
    if hashlib.sha256(server).hexdigest()!=SERVER_SHA256 or hashlib.sha256(sidecar).hexdigest()!=SIDECAR_SHA256:
        raise RuntimeError("CANDIDATE_HASH_MISMATCH")
    compile(server,str(MODULE),"exec")
    compile(sidecar,str(SIDECAR),"exec")
    return server,sidecar

def snapshot(path=DB):
    if not path.is_file():
        raise RuntimeError("JOURNAL_DB_MISSING")
    end = time.monotonic() + 5
    with sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=2) as db:
        db.execute("PRAGMA query_only=ON")
        db.set_progress_handler(lambda: int(time.monotonic()>=end), 5000)
        db.execute("BEGIN")
        leases = list(db.execute("SELECT key,expires_at FROM bridge_leases WHERE key LIKE ? LIMIT 13", ("F3M:%:PORTFOLIO",)))
        if not leases or len(leases)>12:
            raise RuntimeError("LEASE_SCOPE_AMBIGUOUS")
        active = sum(exp>time.time() for _,exp in leases)
        heads = []
        for key,_ in leases:
            row=db.execute("SELECT sequence FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence DESC LIMIT 1",(key,STREAM)).fetchone()
            if row is not None:
                heads.append((key,int(row[0])))
        if len(heads)!=1:
            raise RuntimeError("STREAM_SCOPE_AMBIGUOUS")
        key,head=heads[0]
        balance=equity=margin=positions=foreign=None
        claims=results=0
        saw_event=False
        for seq,raw in db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence DESC LIMIT 2048",(key,STREAM)):
            row=json.loads(raw)
            kind=row.get("Kind")
            d=row.get("Data") or {}
            if not saw_event and kind=="Claim": claims+=1
            if not saw_event and kind=="Result": results+=1
            if kind=="Event": saw_event=True
            if kind in ("Event","Result") and positions is None:
                state=d.get("State")
                if isinstance(state,dict) and isinstance(state.get("Positions"),list):
                    balance=state.get("Balance")
                    equity=state.get("Equity")
                    margin=state.get("Margin")
                    positions=len(state["Positions"])
                    foreign=state.get("Foreign")
            if saw_event and positions is not None: break
        if not saw_event or positions is None:
            raise RuntimeError("BROKER_STATE_UNVERIFIED")
    return {"head":head,"active_leases":active,"balance":balance,"equity":equity,"margin":margin,"positions":positions,"foreign":foreign,"head_pending_claims":max(0,claims-results)}

def flat_idle(s):
    return (s["active_leases"]==0 and s["positions"]==0 and s["margin"]==0 and s["head_pending_claims"]==0 and s["foreign"] is False
        and isinstance(s["balance"],(int,float)) and isinstance(s["equity"],(int,float)) and abs(s["balance"]-s["equity"])<=1e-6)

def unit(*args, check=True):
    return subprocess.run(["systemctl",*args,UNIT],check=check,timeout=45,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode

def health():
    checker="import asyncio; from research.f3m_a9.portfolio_bridge.check_wss import check_route; asyncio.run(check_route('ws://127.0.0.1:25353/f3m/portfolio',test_loopback=True))"
    for _ in range(8):
        try:
            if unit("is-active","--quiet",check=False)==0 and subprocess.run([str(ROOT/".venv/bin/python"),"-c",checker],cwd=ROOT,timeout=8,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:
                return True
        except (OSError,subprocess.TimeoutExpired):
            pass
        time.sleep(1)
    return False

def atomic_install(path,data,metadata):
    fd,name=tempfile.mkstemp(prefix=".f3m110-checkpoint-",dir=path.parent)
    tmp=Path(name)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(),stat.S_IMODE(metadata.st_mode))
            os.fchown(f.fileno(),metadata.st_uid,metadata.st_gid)
            os.fsync(f.fileno())
        os.replace(tmp,path)
        directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(directory)
        finally: os.close(directory)
    finally:
        tmp.unlink(missing_ok=True)

def emit(status, **fields):
    print("F3M_BRIDGE_MAINTENANCE "+json.dumps({"status":status,**fields},sort_keys=True),flush=True)

def backup_db(target,before):
    wal=DB.with_name(DB.name+"-wal")
    estimate=DB.stat().st_size+(wal.stat().st_size if wal.is_file() else 0)
    if shutil.disk_usage(target.parent).free < estimate+256*1024*1024:
        raise RuntimeError("INSUFFICIENT_BACKUP_DISK")
    if available_mib()<256:
        raise RuntimeError("INSUFFICIENT_AVAILABLE_RAM")
    end=time.monotonic()+105
    def progress(status,remaining,total):
        if time.monotonic()>=end:
            raise RuntimeError("BACKUP_TIME_LIMIT")
    with sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True,timeout=3) as source:
        with sqlite3.connect(target,timeout=3) as destination:
            source.backup(destination,pages=64,progress=progress,sleep=.03)
    target.chmod(0o600)
    with target.open("rb") as f:os.fsync(f.fileno())
    if snapshot(target)!=before:
        raise RuntimeError("BACKUP_HEAD_OR_STATE_MISMATCH")
    return target.stat().st_size

def smoke():
    # Completely synthetic DB, removed automatically. Exercises exact deployed
    # bridge class, real Store lease handling and sidecar round-trip.
    code = """
import tempfile, pathlib, hashlib, base64
from research.f3m_a9.portfolio_bridge.server import PortfolioStore
with tempfile.TemporaryDirectory(prefix="f3m110-smoke-") as tmp:
    store=PortfolioStore(pathlib.Path(tmp)/"test.sqlite3")
    try:
        key,lease,stream="F3M:123456:PORTFOLIO","a"*32,"synthetic_Yes_V4"
        store.acquire(key,lease)
        store.append_journal(key,lease,stream,0,[{"Kind":"Event","Data":{"Kind":"Close","Minute":"2026-12-26T00:00:00Z","Observed":"2026-12-26T00:01:00.0000659Z"}}])
        c=store.checkpoint_certify(key,lease,stream,1)
        assert c["complete"]
        data=b"synthetic-only"
        upload="b"*32
        store.checkpoint_begin(key,lease,stream,1,c["digest"],c["boundary"],c["observed"],"c"*64,len(data),hashlib.sha256(data).hexdigest(),upload)
        store.checkpoint_put(key,lease,stream,upload,0,base64.b64encode(data).decode())
        store.checkpoint_publish(key,lease,stream,upload)
        assert store.checkpoint_latest(key,lease,stream)["checkpoint"]["sequence"]==1
        assert base64.b64decode(store.checkpoint_part(key,lease,stream,upload,0)["data"])==data
        assert store._journal_head(key,stream)==1
    finally: store.db.close()
"""
    return subprocess.run([str(ROOT/".venv/bin/python"),"-B","-c",code],cwd=ROOT,timeout=20,
                          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0

def schema_ready():
    with sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True,timeout=2) as db:
        tables={x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'f3m_checkpoint_%'")}
    return {"f3m_checkpoint_scan","f3m_checkpoint_meta","f3m_checkpoint_parts"}<=tables

def main():
    if (os.geteuid()!=0 or MODULE.is_symlink() or not MODULE.is_file() or JOURNAL.is_symlink() or not JOURNAL.is_file()
        or SIDECAR.exists() or SIDECAR.is_symlink() or not DB.is_file() or DB.is_symlink()
        or unit("is-active","--quiet",check=False)!=0):
        raise RuntimeError("SERVICE_OR_MODULE_PREREQUISITE")
    original=MODULE.read_bytes()
    if git_blob(original)!=OLD_BLOB or git_blob(JOURNAL.read_bytes())!=JOURNAL_BLOB:
        raise RuntimeError("UNEXPECTED_INSTALLED_SOURCE")
    replacement,sidecar=verified_payload()
    metadata=MODULE.stat()
    inode=DB.stat().st_ino
    deadline=time.monotonic()+80
    before=snapshot()
    while before["active_leases"] and time.monotonic()<deadline:
        time.sleep(5)
        before=snapshot()
    if not flat_idle(before):
        emit("REFUSED_NOT_FLAT_IDLE",snapshot=before)
        return 2
    if available_mib()<256:
        raise RuntimeError("INSUFFICIENT_AVAILABLE_RAM")
    backup_dir=Path("/var/backups/rizan-f3m-release")/("durable-checkpoint-"+str(time.time_ns()))
    backup_dir.mkdir(parents=True,mode=0o700)
    backup=backup_dir/"server.py"
    backup.write_bytes(original);backup.chmod(0o600)
    with backup.open("rb") as f:os.fsync(f.fileno())
    if backup.read_bytes()!=original:
        raise RuntimeError("BACKUP_VERIFICATION")
    emit("PREFLIGHT_PASS",snapshot=before,ram_available_mib=available_mib())
    stopped=False
    changed=False
    stage="stop"
    try:
        stopped=True
        unit("stop")
        stage="recheck"
        at_stop=snapshot()
        if at_stop!=before or not flat_idle(at_stop):
            raise RuntimeError("STATE_CHANGED_DURING_STOP")
        stage="backup_db"
        backup_size=backup_db(backup_dir/"f3m-portfolios.sqlite3",before)
        emit("BACKUP_PASS",backup_bytes=backup_size,head=before["head"])
        stage="install"
        changed=True
        atomic_install(SIDECAR,sidecar,metadata)
        atomic_install(MODULE,replacement,metadata)
        if MODULE.read_bytes()!=replacement or SIDECAR.read_bytes()!=sidecar:
            raise RuntimeError("INSTALL_VERIFY")
        stage="isolated_smoke"
        if not smoke():raise RuntimeError("CHECKPOINT_SMOKE_FAILED")
        stage="start"
        unit("start")
        stopped=False
        stage="health"
        if not health() or not schema_ready():
            raise RuntimeError("CHECKPOINT_HEALTH_OR_SCHEMA")
        stage="postcheck"
        after=snapshot()
        if DB.stat().st_ino!=inode or after["head"]!=before["head"] or not flat_idle(after):
            emit("HEALTHY_POSTCHECK_CHANGED",before=before,after=after,server_sha256=SERVER_SHA256)
            return 3
        emit("PASS",before=before,after=after,server_sha256=SERVER_SHA256,sidecar_sha256=SIDECAR_SHA256,
             health="PASS",sidecar_smoke="PASS",sidecar_schema=True,backup_bytes=backup_size,
             journal_unchanged=True,ram_available_mib=available_mib())
        return 0
    except BaseException as error:
        # Restore code, never restore/rewrite the financial DB. Sidecar tables
        # are separate and can remain empty after rollback. Preserve backup.
        try:
            if changed:
                unit("stop",check=False)
                atomic_install(MODULE,backup.read_bytes(),metadata)
                SIDECAR.unlink(missing_ok=True)
                unit("start")
            elif stopped:
                unit("start")
            rollback_ok=health() and MODULE.read_bytes()==original and not SIDECAR.exists()
        except BaseException:
            rollback_ok=False
        emit("ROLLED_BACK" if rollback_ok else "ROLLBACK_UNVERIFIED",stage=stage,error=type(error).__name__,
             reason=str(error) if isinstance(error,RuntimeError) else "CHECK_FAILED")
        return 4

if __name__=="__main__":
    os.umask(0o077)
    try:
        raise SystemExit(main())
    except Exception as error:
        emit("REFUSED_OR_FAILED",error=type(error).__name__,reason=str(error) if isinstance(error,RuntimeError) else "CHECK_FAILED")
        raise SystemExit(5)
