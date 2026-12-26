"""Prepare isolated, publicly trusted IP certificate; no nginx changes."""
import subprocess,pathlib,shutil,os,json,re,time,socket
IP="202.74.74.172"
BASE=pathlib.Path("/opt/rizan-f3m-ipcert")
STATE=pathlib.Path("/var/lib/rizan-f3m-ipcert")
def emit(status,**fields):print("F3M110_IP_CERT_PREPARE "+json.dumps({"status":status,**fields},sort_keys=True),flush=True)
def execute(args,t=90):
    try:return subprocess.run(args,capture_output=True,text=True,timeout=t)
    except subprocess.TimeoutExpired:return None
def reason(p):
    if p is None:return "TIMEOUT"
    d=(p.stderr+p.stdout).lower()
    for phrase,key in [("connection refused","CONNECTION_REFUSED"),("timed out","TIMEOUT"),("unauthorized","ACME_UNAUTHORIZED"),("address already in use","PORT_IN_USE"),("no matching distribution","DEPENDENCY_UNAVAILABLE"),("unrecognized arguments","UNSUPPORTED_ARGUMENT"),("rate limit","ACME_RATE_LIMIT"),("certificate profile","ACME_PROFILE"),("permission denied","PERMISSION_DENIED"),("failed to create","CREATE_FAILED")]:
        if phrase in d:return key
    return "NONZERO_EXIT"
def require(p,stage):
    if p is None or p.returncode:
        emit("FAILED",stage=stage,reason=reason(p));raise SystemExit(1)
def main():
    m=re.search(r"^MemAvailable:\s+(\d+) kB",pathlib.Path("/proc/meminfo").read_text(),re.M)
    if not m or int(m.group(1))<256*1024 or shutil.disk_usage("/opt").free<1024*1024*1024:
        emit("REFUSED_RESOURCE_PRECONDITION");return 2
    ips={x[4][0] for x in socket.getaddrinfo("rizan-bridge.duckdns.org",25345,type=socket.SOCK_STREAM)}
    if IP not in ips:
        emit("REFUSED_IP_MISMATCH");return 2
    for d in (BASE,STATE):
        if d.is_symlink():emit("REFUSED_SYMLINK");return 2
        d.mkdir(mode=0o700,exist_ok=True)
        d.chmod(0o700)
    v=BASE/"venv";cb=v/"bin"/"certbot"
    if not cb.exists():
        emit("INSTALL_ISOLATED_CLIENT")
        require(execute(["python3","-m","venv",str(v)],40),"venv")
        require(execute(["nice","-n","10",str(v/"bin/pip"),"install","--only-binary=:all:","--no-cache-dir","--disable-pip-version-check","certbot==5.4.0"],200),"pip")
    verify=execute([str(cb),"--version"],15)
    require(verify,"version")
    if "certbot 5.4.0" not in verify.stdout+verify.stderr:
        emit("REFUSED_VERSION");return 2
    emit("ACME_REQUEST")
    cmd=[str(cb),"certonly","--standalone","--http-01-port","80","--ip-address",IP,"--cert-name","f3m-ip-alt","--preferred-profile","shortlived","--non-interactive","--agree-tos","--register-unsafely-without-email","--config-dir",str(STATE/"config"),"--work-dir",str(STATE/"work"),"--logs-dir",str(STATE/"logs")]
    require(execute(cmd,150),"issue")
    p=STATE/"config/live/f3m-ip-alt"
    require(execute(["openssl","x509","-in",str(p/"cert.pem"),"-noout","-checkip",IP],8),"ip_san")
    require(execute(["openssl","x509","-in",str(p/"cert.pem"),"-noout","-checkend","86400"],8),"expiry")
    require(execute(["openssl","verify","-CAfile","/etc/ssl/certs/ca-certificates.crt","-untrusted",str(p/"chain.pem"),str(p/"cert.pem")],8),"trust")
    v=execute(["openssl","x509","-in",str(p/"cert.pem"),"-noout","-enddate"],8)
    emit("PREPARED",validPublicIpSan=True,expires=v.stdout.strip() if v and v.returncode==0 else None,nginxChanged=False)
    return 0
try:raise SystemExit(main())
except SystemExit:raise
except Exception as e:emit("FAILED",reason=type(e).__name__);raise SystemExit(1)
