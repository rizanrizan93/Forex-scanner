import pathlib,subprocess,shutil,re,json,socket,ssl,datetime,os
def run(a,t=8):
    try:return subprocess.run(a,capture_output=True,text=True,timeout=t)
    except (OSError,subprocess.TimeoutExpired):return None
out={"utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
s=run(["ss","-H","-lnt"]);out["ports"]={}
if s and not s.returncode:
    for l in s.stdout.splitlines():
        p=l.split()
        if len(p)>3:
            n=p[3].rsplit(":",1)[-1]
            if n in ("80","443","25345","25353"):out["ports"][n]=out["ports"].get(n,0)+1
base="rizan-bridge.duckdns.org"
try: ip={x[4][0] for x in socket.getaddrinfo(base,25345,type=socket.SOCK_STREAM)}
except OSError: ip=set()
candidates=[]
for p in list(pathlib.Path("/etc/letsencrypt/live").glob("*/fullchain.pem"))[:30]:
    x=run(["openssl","x509","-in",str(p),"-noout","-ext","subjectAltName","-checkend","172800"])
    if not x or x.returncode:continue
    for n in re.findall(r"DNS:([A-Za-z0-9.-]+)",x.stdout):
        if n==base or n.startswith("*.") or not n.lower().startswith("rizan"):continue
        try:
            a={v[4][0] for v in socket.getaddrinfo(n,25345,type=socket.SOCK_STREAM)}
            if a&ip:candidates.append(n)
        except OSError:pass
out["existingValidSameVpsAlternateDns"]=sorted(set(candidates))
out["certbotInstalled"]=bool(shutil.which("certbot"))
if out["certbotInstalled"]:
    v=run(["certbot","--version"],10); h=run(["certbot","--help","all"],15)
    out["certbotVersion"]=re.search(r"certbot\s+([\d.]+)",(v.stdout+v.stderr)).group(1) if v and re.search(r"certbot\s+([\d.]+)",v.stdout+v.stderr) else None
    out["certbotIpSupport"]="--ip-address" in h.stdout if h else None
    out["certbotProfileSupport"]=bool(h and ("--preferred-profile" in h.stdout or "--required-profile" in h.stdout))
out["otherAcmeClients"]={n:bool(shutil.which(n)) for n in ("lego","acme.sh","dehydrated")}
print("F3M110_ALT_ENDPOINT_PREFLIGHT "+json.dumps(out,sort_keys=True),flush=True)
