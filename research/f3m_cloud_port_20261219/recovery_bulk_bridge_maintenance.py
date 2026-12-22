"""Authorized, narrow F3M journal reader maintenance. No account lease or orders."""
import hashlib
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
MODULE = ROOT / "research/f3m_a9/portfolio_bridge/journal.py"
DB = Path("/var/lib/rizan-f3m-bridge/f3m-portfolios.sqlite3")
STREAM = "F3M106_Yes_V4"
OLD_BLOB = "7f334bc4e6f273e55ace31868eee305e6195ff82"

def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def patched_source(data):
    if git_blob(data) != OLD_BLOB:
        raise RuntimeError("UNEXPECTED_INSTALLED_SOURCE")
    source = data.decode("utf-8")
    old = """    def read_journal(self, key, lease, stream, after, limit):
        self._journal_address(stream, after)
        if type(limit) is not int or not 1 <= limit <= 128:"""
    new = old.replace("<= 128", "<= 1024")
    a = """            ).fetchall()
            # Bound each response independently of row count, below wire limits.
            page, size = [], 0
            for sequence, payload in rows:
                length = len(payload.encode("utf-8"))
                if page and size + length > 512 * 1024:
                    break
                page.append({"sequence": sequence, "record": json.loads(payload)})
                size += length"""
    b = """            )
            # Pull only as many rows as fit the existing wire byte cap. A large
            # requested limit must not materialize hundreds of bootstrap chunks.
            page, size = [], 0
            try:
                for sequence, payload in rows:
                    length = len(payload.encode("utf-8"))
                    if page and size + length > 512 * 1024:
                        break
                    page.append({"sequence": sequence, "record": json.loads(payload)})
                    size += length
            finally:
                rows.close()"""
    if source.count(old) != 1 or source.count(a) != 1:
        raise RuntimeError("PATCH_ANCHOR_MISMATCH")
    result = source.replace(old, new).replace(a, b)
    compile(result, str(MODULE), "exec")
    return result.encode("utf-8")

def snapshot():
    if not DB.is_file():
        raise RuntimeError("JOURNAL_DB_MISSING")
    end = time.monotonic() + 5
    with sqlite3.connect(DB.as_uri()+"?mode=ro", uri=True, timeout=2) as db:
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
        balance=equity=margin=positions=None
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
            if saw_event and positions is not None: break
        if not saw_event or positions is None:
            raise RuntimeError("BROKER_STATE_UNVERIFIED")
    return {"head":head,"active_leases":active,"balance":balance,"equity":equity,"margin":margin,"positions":positions,"head_pending_claims":max(0,claims-results)}

def flat_idle(s):
    return s["active_leases"]==0 and s["positions"]==0 and s["margin"]==0 and s["head_pending_claims"]==0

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

def atomic_install(data,metadata):
    fd,name=tempfile.mkstemp(prefix=".journal-recovery-",dir=MODULE.parent)
    tmp=Path(name)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(),stat.S_IMODE(metadata.st_mode))
            os.fchown(f.fileno(),metadata.st_uid,metadata.st_gid)
            os.fsync(f.fileno())
        os.replace(tmp,MODULE)
        directory=os.open(MODULE.parent,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(directory)
        finally: os.close(directory)
    finally:
        tmp.unlink(missing_ok=True)

def emit(status, **fields):
    print("F3M_BRIDGE_MAINTENANCE "+json.dumps({"status":status,**fields},sort_keys=True),flush=True)

def main():
    if os.geteuid()!=0 or MODULE.is_symlink() or not MODULE.is_file() or unit("is-active","--quiet",check=False)!=0:
        raise RuntimeError("SERVICE_OR_MODULE_PREREQUISITE")
    original=MODULE.read_bytes()
    replacement=patched_source(original)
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
    backup_dir=Path("/var/backups/rizan-f3m-release")/("recovery-bulk-"+str(time.time_ns()))
    backup_dir.mkdir(parents=True,mode=0o700)
    backup=backup_dir/"journal.py"
    backup.write_bytes(original)
    backup.chmod(0o600)
    with backup.open("rb") as f: os.fsync(f.fileno())
    if backup.read_bytes()!=original:
        raise RuntimeError("BACKUP_VERIFICATION")
    emit("PREFLIGHT_PASS",snapshot=before)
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
        stage="install"
        changed=True
        atomic_install(replacement,metadata)
        if MODULE.read_bytes()!=replacement:
            raise RuntimeError("INSTALL_VERIFY")
        stage="start"
        unit("start")
        stopped=False
        stage="health"
        if not health():
            raise RuntimeError("HEALTH_CHECK")
        stage="postcheck"
        after=snapshot()
        if DB.stat().st_ino!=inode or after["head"]!=before["head"] or not flat_idle(after):
            # Do not restart/revert a healthy bridge if an unexpected owner
            # reconnect has already occurred; notify for immediate audit.
            emit("HEALTHY_POSTCHECK_CHANGED",before=before,after=after,source_sha256=hashlib.sha256(replacement).hexdigest())
            return 3
        emit("PASS",before=before,after=after,source_sha256=hashlib.sha256(replacement).hexdigest(),health="PASS",journal_unchanged=True)
        return 0
    except BaseException as error:
        # Restore only code: never restore/rewrite the financial DB.
        try:
            if changed:
                unit("stop",check=False)
                atomic_install(backup.read_bytes(),metadata)
                unit("start")
            elif stopped:
                unit("start")
            rollback_ok=health() and MODULE.read_bytes()==original
        except BaseException:
            rollback_ok=False
        emit("ROLLED_BACK" if rollback_ok else "ROLLBACK_UNVERIFIED",stage=stage,error=type(error).__name__)
        return 4

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        emit("REFUSED_OR_FAILED",error=type(error).__name__,reason=str(error) if isinstance(error,RuntimeError) else "CHECK_FAILED")
        raise SystemExit(5)
