"""Run the CP88 financial replay on exact canonical inputs, never synthetic data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

from run_replay import CANONICAL, SIGNALS, digest, verify, HERE

def locate(root, names):
    for f in sorted(root.rglob(next(iter(names)))):
        if all((f.parent / k).is_file() for k in names):
            try:
                verify(f.parent, names)
                return f.parent
            except ValueError:
                continue
    raise FileNotFoundError("No hash-matching complete input set: " + ", ".join(names))

def materialize_cache(cache, out):
    if cache.is_dir():
        return cache
    if not cache.is_file():
        raise FileNotFoundError(cache)
    out.mkdir()
    with zipfile.ZipFile(cache) as z:
        for name, expected in {**CANONICAL, **SIGNALS}.items():
            for member in z.infolist():
                if member.is_dir() or Path(member.filename).name != name:
                    continue
                temp = out / (name + ".tmp")
                with z.open(member) as src, temp.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                if digest(temp) == expected:
                    temp.rename(out / name)
                    break
                temp.unlink()
    verify(out, CANONICAL)
    return out

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--dotnet", type=Path, default=None)
    p.add_argument("--runtime", type=Path, default=None)
    p.add_argument("--preflight-only", action="store_true")
    p.add_argument("--costs", nargs="+", type=int, choices=(1, 2), default=[1, 2])
    p.add_argument("--controls", action="store_true")
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    cache = materialize_cache(a.cache.resolve(), out / "cache")
    inputs = locate(cache, CANONICAL)
    (out / "input_manifest.json").write_text(json.dumps({"inputs": CANONICAL, "source": str(inputs)}, indent=2)+"\n")
    if a.preflight_only:
        print("CP88_CANONICAL_INPUTS_PASS")
        return
    dotnet = a.dotnet or (Path(shutil.which("dotnet")) if shutil.which("dotnet") else None)
    if dotnet is None:
        raise RuntimeError("dotnet is unavailable")
    dotnet = dotnet.resolve()
    def run(script, *args):
        subprocess.run([sys.executable, str(HERE / script), *map(str, args)], check=True)
    try:
        source = locate(cache, SIGNALS)
    except FileNotFoundError:
        run("restore_source15.py", inputs, out / "source-restore")
        source = out / "source-restore" / "cp17_source"
        verify(source, SIGNALS)
    tape = out / "cp17b"
    run("prepare_v9_cp17b.py", "--inputs", inputs, "--source15", source, "--output", tape)
    runtime = a.runtime.resolve() if a.runtime else out / "native" / "build" / "NovemberReplay.dll"
    if not a.runtime:
        run("prepare_cp56.py", out / "native", "--dotnet", dotnet)
    subprocess.run([str(dotnet), str(runtime), "--unified-selftest"], check=True)
    jobs = [("CP88", "v9-cp17b-donor", ["--cp88-growth-only"])]
    if a.controls:
        jobs += [("unified-control", "v9-cp17b-donor", []), ("legacy-CP17B", "legacy", [])]
    failures = []
    for label, arm, flags in jobs:
        for cost in a.costs:
            dest = out / (label + "_B" + str(cost))
            cmd = [sys.executable, str(HERE / "run_replay.py"), arm, str(cost),
                   "--inputs", str(inputs), "--source15", str(source), "--cp17b-tape", str(tape),
                   "--runtime", str(runtime), "--dotnet", str(dotnet), "--path", "B",
                   "--output", str(dest), *flags]
            result = subprocess.run(cmd)
            if result.returncode or not (dest / "receipt.json").is_file():
                failures.append({"arm": label, "cost": cost, "exit": result.returncode})
            print("CP88_RUN_STATUS", label, cost, result.returncode, flush=True)
    (out / "runner_status.json").write_text(json.dumps({"failures": failures}, indent=2)+"\n")
    if failures:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
