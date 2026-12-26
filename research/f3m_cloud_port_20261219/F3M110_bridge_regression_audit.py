import datetime, hashlib, json, pathlib, re, subprocess, time, os
UTC=datetime.timezone.utc
baseline=datetime.datetime(2026,12,24,11,48,tzinfo=UTC).timestamp()
maintenance=datetime.datetime(2026,12,26,10,37,52,tzinfo=UTC).timestamp()
def iso(t):return datetime.datetime.fromtimestamp(t,UTC).isoformat()
def run(args,timeout=8):
    try:return subprocess.run(args,capture_output=True,text=True,timeout=timeout)
    except (OSError,subprocess.TimeoutExpired):return None
def metadata(paths):
    times=[]; metadata_times=[]
    for p in paths:
        try:
            s=p.stat()
            if p.is_file():times.append(s.st_mtime);metadata_times.append(s.st_ctime)
        except OSError:pass
    return {"files":len(times),"mtimeAfterKnownV109":sum(t>=baseline for t in times),"mtimeAfterMaintenance":sum(t>=maintenance for t in times),"latestMtime":iso(max(times)) if times else None,"latestCtime":iso(max(metadata_times)) if metadata_times else None}
def listed(root):
    p=pathlib.Path(root)
    if not p.exists():return []
    try:return list(p.rglob("*"))[:300]
    except OSError:return []
root=pathlib.Path("/opt/rizan-f3m/research/f3m_a9/portfolio_bridge")
result={"utc":iso(time.time())}
checks={}
for name,expected in [("server.py","024d0e726f1d0887e8aaaa7e13d4ba4423596a81d307f6d10053caa46c524623"),("checkpoint_store.py","4d99fa9470fc2cd2d576ea12903717ef9f90920dc689694a7443e7533a16f973")]:
    path=root/name
    try:checks[name]={"matchesQualified":hashlib.sha256(path.read_bytes()).hexdigest()==expected,"mtime":iso(path.stat().st_mtime)}
    except OSError:checks[name]={"readable":False}
result["installedCode"]=checks
oldblob="157296a25ddbe47411f3e4d578231f7f1d6417ba"
backups=sorted(pathlib.Path("/var/backups/rizan-f3m-release").glob("durable-checkpoint-*/server.py"),key=lambda p:p.parent.name,reverse=True)
if backups:
    try:
        b=backups[0].read_bytes()
        result["previousServerBackupMatches"]=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==oldblob
    except OSError:result["previousServerBackupMatches"]=None
else:result["previousServerBackupMatches"]=None
s=run(["ss","-H","-lntp"])
ports={}; units={"rizan-f3m-bridge.service"}
if s and s.returncode==0:
    for line in s.stdout.splitlines():
        fields=line.split()
        if len(fields)<4:continue
        port=fields[3].rsplit(":",1)[-1]
        if port not in ("25345","25353"):continue
        e=ports.setdefault(port,{"listeners":0,"processes":set(),"families":set(),"units":set()})
        e["listeners"]+=1
        local=fields[3]
        e["families"].add("ipv6" if local.startswith("[") else "wildcard" if local.startswith("*") else "ipv4")
        for name,pid in re.findall(r'\("([A-Za-z0-9_.-]+)",pid=(\d+)',line):
            e["processes"].add(name)
            try:
                cgroup=pathlib.Path("/proc")/pid/"cgroup"
                for u in re.findall(r"/([A-Za-z0-9_.@-]+\.service)(?:/|$)",cgroup.read_text()):
                    e["units"].add(u);units.add(u)
            except OSError:pass
    result["listeners"]={k:{a:sorted(b) if isinstance(b,set) else b for a,b in v.items()} for k,v in ports.items()}
else:result["listeners"]=None
unit_status={}
for unit in sorted(units):
    props=["ActiveState","SubState","ActiveEnterTimestamp","ExecMainStartTimestamp","NRestarts","FragmentPath","DropInPaths"]
    x=run(["systemctl","show",unit]+["-p"+prop for prop in props])
    if x is None or x.returncode:continue
    props=dict(l.split("=",1) for l in x.stdout.splitlines() if "=" in l)
    paths=[pathlib.Path(p) for p in [props.get("FragmentPath",""),*props.get("DropInPaths","").split()] if p.startswith("/")]
    unit_status[unit]={k:props[k] for k in ["ActiveState","SubState","ActiveEnterTimestamp","ExecMainStartTimestamp","NRestarts"] if k in props}
    unit_status[unit]["unitFileMetadata"]=metadata(paths)
result["services"]=unit_status
result["frontendConfigMetadata"]={}
for d in ["/etc/nginx","/etc/stunnel","/etc/haproxy","/etc/caddy"]:
    paths=listed(d)
    if paths:
        conf=[p for p in paths if p.is_file() and (p.suffix in (".conf",".cfg",".ini") or p.parent.name in ("sites-enabled","sites-available") or p.name=="Caddyfile")]
        result["frontendConfigMetadata"][d]=metadata(conf)
result["firewallConfigMetadata"]=metadata([pathlib.Path(x) for x in ["/etc/ufw/user.rules","/etc/ufw/user6.rules","/etc/nftables.conf","/etc/iptables/rules.v4","/etc/iptables/rules.v6"]])
result["publicCertificateMetadata"]=metadata([pathlib.Path("/etc/letsencrypt/live/rizan-bridge.duckdns.org/fullchain.pem"),pathlib.Path("/etc/letsencrypt/live/rizan-bridge.duckdns.org/cert.pem")])
try:
    m=re.search(r"^MemAvailable:\s+(\d+) kB",pathlib.Path("/proc/meminfo").read_text(),re.M)
    result["availableRamMiB"]=round(int(m.group(1))/1024) if m else None
except OSError:pass
print("F3M110_BRIDGE_REGRESSION "+json.dumps(result,sort_keys=True),flush=True)
