import collections, datetime, json, re, shutil, subprocess, time
def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()
def run(args, timeout=8):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
out={"startedUtc":utc()}
s=run(["ss","-H","-lnt"])
listeners={}
if s and s.returncode==0:
    for line in s.stdout.splitlines():
        p=line.split()
        if len(p)>3:
            port=p[3].rsplit(":",1)[-1]
            if port in ("25345","25353"):
                listeners[port]=listeners.get(port,0)+1
out["listeners"]=listeners if s and s.returncode==0 else None
counts=collections.Counter()
if shutil.which("tcpdump"):
    t=time.monotonic()
    p=run(["timeout","110s","tcpdump","-p","-nn","-l","-tt","-s","96","-c","250","-i","any","tcp port 25345 and (tcp[tcpflags] & (tcp-syn|tcp-rst) != 0)"],120)
    out["captureMode"]="tcp_control_headers_only"
    out["captureSeconds"]=round(time.monotonic()-t,2)
    if p is not None:
        out["captureExitCode"]=p.returncode
        out["captureUsable"]=p.returncode in (0,124)
        for line in p.stdout.splitlines():
            m=re.search(r"\b(\S+)\s+>\s+(\S+):\s+Flags\s+\[([^\]]+)\]",line)
            if not m: continue
            src,dst,flags=m.groups()
            if not dst.endswith(".25345") and not src.endswith(".25345"): continue
            direction="in" if dst.endswith(".25345") else "out"
            kind="syn_ack" if "S" in flags and "." in flags else "syn" if "S" in flags else "rst" if "R" in flags else "other"
            counts[direction+"_"+kind]+=1
        out["packetLimitReached"]=sum(counts.values())>=250
    else:
        out["captureUsable"]=False
else:
    out["captureMode"]="ss_sample_only"
    out["captureUsable"]=False
    observations=collections.Counter()
    for _ in range(55):
        p=run(["ss","-H","-nt","sport","=",":25345"])
        if p and p.returncode==0:
            observations["samples"]+=1
            for l in p.stdout.splitlines():
                fields=l.split()
                if fields and fields[0] in ("SYN-RECV","ESTAB"):
                    observations[fields[0]]+=1
        time.sleep(2)
    out["socketObservations"]=dict(observations)
out["controlPacketCounts"]=dict(counts)
out["finishedUtc"]=utc()
print("F3M110_INGRESS_OBSERVATION "+json.dumps(out,sort_keys=True),flush=True)
