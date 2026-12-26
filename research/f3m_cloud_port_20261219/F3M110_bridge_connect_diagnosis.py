#!/usr/bin/env python3
"""Read-only incident diagnosis. Never authenticate, acquire a lease, or print raw logs."""
import collections,datetime,json,pathlib,re,sqlite3,subprocess,time
root=pathlib.Path("/opt/rizan-f3m")
dbpath=pathlib.Path("/var/lib/rizan-f3m-bridge/f3m-portfolios.sqlite3")
unit="rizan-f3m-bridge.service"
def probe(code):
    try:
        p=subprocess.run([str(root/".venv/bin/python"),"-c",code],cwd=root,timeout=20,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return p.returncode==0
    except Exception:return False
health=probe("import asyncio; from research.f3m_a9.portfolio_bridge.check_wss import check_route; asyncio.run(check_route('ws://127.0.0.1:25353/f3m/portfolio',test_loopback=True))")
patterns={
"opening_handshake_failed":r"opening handshake failed",
"invalid_message":r"\bInvalidMessage\b","invalid_upgrade":r"\bInvalidUpgrade\b",
"invalid_header":r"\bInvalidHeader\b","eof":r"\bEOFError\b","connection_closed":r"\bConnectionClosed(?:Error|OK)?\b",
"timeout":r"\b(?:TimeoutError|TimeoutException)\b","ssl_error":r"\b(?:SSLError|SSLCertVerificationError)\b",
"database_locked":r"database is locked","sqlite_operational":r"\bOperationalError\b",
"history_not_ready":r"F3M_HISTORY_NOT_READY","auth_failed":r"\bAUTH_FAILED\b",
"lease_busy":r"\bLEASE_BUSY\b","lease_expired":r"\bLEASE_EXPIRED\b",
"lease_invalid":r"F3M_ACCOUNT_OR_LEASE_INVALID","contract_invalid":r"F3M_CONTRACT_OR_PATH_INVALID",
"connection_reset":r"\bConnectionResetError\b","broken_pipe":r"\bBrokenPipeError\b",
"attribute_error":r"\bAttributeError\b","type_error":r"\bTypeError\b","value_error":r"\bValueError\b",
"os_error":r"\bOSError\b","key_error":r"\bKeyError\b","file_not_found":r"\bFileNotFoundError\b",
"network_unreachable":r"Network is unreachable","http_400":r"HTTP(?:/1\.1)? 400","http_request_invalid":r"did not receive a valid HTTP request",
"exception_category":r"\bException\b"
}
try:
    p=subprocess.run(["journalctl","-u",unit,"--since","30 minutes ago","-n","400","--no-pager","-o","json"],timeout=10,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    counts=collections.Counter(); recent=[]; rows=0
    for line in p.stdout.splitlines():
        try:j=json.loads(line)
        except ValueError:continue
        rows+=1;msg=j.get("MESSAGE","")
        if not isinstance(msg,str):continue
        categories=[k for k,v in patterns.items() if re.search(v,msg,re.I)]
        if categories:
            counts.update(categories);recent.append({"utc":datetime.datetime.fromtimestamp(int(j.get("__REALTIME_TIMESTAMP",0))/1e6,datetime.timezone.utc).isoformat(),"categories":categories})
    log_scope={"status":"read_only","rows":rows,"exit":p.returncode,"categories":dict(counts),"last_matches":recent[-8:]}
except Exception as e:log_scope={"status":"unverified","error_type":type(e).__name__}
state={"status":"unverified"}
try:
    with sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True,timeout=2) as db:
        db.execute("PRAGMA query_only=ON")
        leases=list(db.execute("SELECT key,expires_at FROM bridge_leases WHERE key LIKE ? LIMIT 13",("F3M:%:PORTFOLIO",)))
        stream="F3M106_Yes_V4"; heads=[]
        for key,exp in leases:
            h=db.execute("SELECT sequence FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence DESC LIMIT 1",(key,stream)).fetchone()
            if h:
                cp=db.execute("SELECT seq,size FROM f3m_checkpoint_meta WHERE key=? AND stream=? AND published=1 ORDER BY seq DESC LIMIT 1",(key,stream)).fetchone()
                heads.append({"head":h[0],"lease_active":exp>time.time(),"lease_seconds_left":round(exp-time.time(),1),"checkpoint_sequence":cp[0] if cp else None,"checkpoint_size":cp[1] if cp else None})
        state={"status":"observed","lease_count":len(leases),"active_leases":sum(exp>time.time() for _,exp in leases),"stream":stream,"streams":heads}
except Exception as e:state={"status":"unverified","error_type":type(e).__name__}
print("F3M110_BRIDGE_DIAG "+json.dumps({"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"loopback_health":health,"log_scope":log_scope,"state":state,"broker_orders_sent":0,"lease_acquired":False,"service_changed":False}))
