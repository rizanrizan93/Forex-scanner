"""Run and audit reproducible paired intraminute controller paths."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

from audit_controller_path import audit
from run_replay import CANONICAL, HERE, SIGNALS, digest

ARM = "rank-xau-downside-guard"
START = 2026120701
TARGET = 200
RISK_LIMIT = 60


def seed_at(index):
    token = f"RIZAN-CP51:{START+index}".encode("ascii")
    return int.from_bytes(hashlib.sha256(token).digest()[:8], "big")


def path_at(root, index, cost):
    return root / f"cp51-path-{index:03d}-B{cost}"


def execute(root, index, cost, args):
    path = path_at(root,index,cost)
    if path.exists():
        raise ValueError(f"Unfinished execution, retain and inspect {path} before retry")
    subprocess.run([sys.executable, str(HERE/"run_replay.py"), ARM, str(cost),
                   "--path-seed",str(seed_at(index)),"--inputs",str(args.inputs),
                   "--source15",str(args.source15),"--runtime",str(args.runtime),
                   "--dotnet",str(args.dotnet),"--output",str(path)], check=True)
    return index, cost


def upper_bound(n, breaches):
    if not n or breaches == n:
        return 1.0
    lo, hi = 0., 1.
    for _ in range(48):
        p = (lo+hi)/2
        cdf = math.fsum(math.comb(n,k) * p**k * (1-p)**(n-k) for k in range(breaches+1))
        if cdf < .05:
            hi = p
        else:
            lo = p
    return hi


def summary(rows):
    dd = sorted(x["floating_dd_pct"] for x in rows)
    n = len(dd)
    count = sum(x>=RISK_LIMIT for x in dd)
    upper = upper_bound(n,count)
    return {
        "completed_paths": n,
        "drawdown_ge60": count,
        "one_sided_exact_95_breach_upper": upper,
        "empirical_dd_p95": dd[math.ceil(.95*n)-1] if n >= TARGET else None,
        "highest_floating_dd_pct": max(dd, default=None),
        "minimum_balance": min((x["ending_balance"] for x in rows),default=None),
        "maximum_balance": max((x["ending_balance"] for x in rows),default=None),
        "qualification": n >= TARGET and upper < .05
            and all(x["margin_max_pct"] <= 50 for x in rows),
    }


def load_path(root, index, cost, runtime_sha):
    path = path_at(root,index,cost)
    data = audit(path)
    if (data["runtime_sha256"]!=runtime_sha or data["arm"]!=ARM or
        data["seed"]!=seed_at(index) or data["cost"]!=cost or
        data["canonical_inputs"]!=CANONICAL or data["source15_signal_hashes"]!=SIGNALS):
        raise ValueError(f"Invalid path provenance {path}")
    duration = (path/"exit_code").stat().st_mtime - (path/"run.json").stat().st_mtime
    return dict(index=index, native_elapsed_seconds=duration, **data)


def save(args, completed):
    rows = [completed[k] for k in sorted(completed)]
    costs={str(c):summary([x for x in rows if x["cost"]==c]) for c in (1,2)}
    result = {"status":"FULL_PREREGISTERED_SET" if all(x["completed_paths"]==TARGET for x in costs.values())
              else "PARTIAL_ENSEMBLE_NO_TAIL_QUALIFICATION",
        "scope":"Intraminute execution Monte Carlo conditional on fixed canonical OHLC; controller re-executed.",
        "prereg":"CP51_DOWNSIDE_VALIDATION_PREREG.json",
        "seed_start":START,"required_per_cost":TARGET,"cost":costs,"rows":rows}
    temporary=args.output.with_suffix(".tmp")
    temporary.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    temporary.replace(args.output)


if __name__ == "__main__":
    p=ArgumentParser()
    for name in ("runs","inputs","source15","runtime","dotnet","output"):
        p.add_argument(f"--{name}", type=Path, required=True)
    p.add_argument("--batch", type=int, default=0, help="Launch only the first N preregistered paired seed indices.")
    p.add_argument("--jobs", type=int, choices=(1,2), default=1)
    a=p.parse_args()
    if not 0 <= a.batch <= TARGET:
        p.error("Batch must be in [0, 200]")
    identity = digest(a.runtime)
    trials = [(i,c) for i in range(TARGET) for c in (1,2)]
    completed = {(i,c):load_path(a.runs,i,c,identity) for i,c in trials
                 if (path_at(a.runs,i,c)/"exit_code").is_file()}
    save(a,completed)
    if a.batch:
        from concurrent.futures import as_completed
        missing = [(i,c) for i,c in trials if i < a.batch and (i,c) not in completed]
        with ThreadPoolExecutor(max_workers=a.jobs) as pool:
            for task in as_completed([pool.submit(execute,a.runs,i,c,a) for i,c in missing]):
                i,c = task.result()
                completed[i,c] = load_path(a.runs,i,c,identity)
                save(a,completed)
