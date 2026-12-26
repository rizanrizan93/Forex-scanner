import collections,datetime,json,re,shutil,subprocess,time
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
out={"startedUtc":now()}
try:
    p=subprocess.run(["timeout","110s","tcpdump","-p","-nn","-l","-tt","-s","96","-c","500","-i","any","tcp port 25345 and (tcp[tcpflags] & (tcp-syn|tcp-rst) != 0)"],capture_output=True,text=True,timeout=120)
    out["exit"]=p.returncode
    m=re.search(r"(\d+) packets captured",p.stderr);out["captured"]=int(m.group(1)) if m else None
    ctr=collections.Counter();buckets=collections.defaultdict(collections.Counter)
    for line in p.stdout.splitlines():
        m=re.search(r"\b(\S+)\s+>\s+(\S+):\s+Flags\s+\[([^\]]+)\]",line)
        if not m:continue
        src,dst,flags=m.groups()
        if not dst.endswith(".25345") and not src.endswith(".25345"):continue
        d="in" if dst.endswith(".25345") else "out"
        k="syn_ack" if "S" in flags and "." in flags else "syn" if "S" in flags else "rst" if "R" in flags else "other"
        key=d+"_"+k;ctr[key]+=1
        try:
            stamp=int(float(line.split()[0]));bucket=str(stamp//10*10);buckets[bucket][key]+=1
        except (ValueError,IndexError):pass
    out["counts"]=dict(ctr);out["epoch10sBuckets"]=dict(buckets)
    out["parsed"]=sum(ctr.values());out["usable"]=p.returncode in (0,124) and out["captured"]==out["parsed"]
except (OSError,subprocess.TimeoutExpired):out["usable"]=False
out["finishedUtc"]=now()
print("F3M110_INGRESS_CONTROL "+json.dumps(out,sort_keys=True),flush=True)
