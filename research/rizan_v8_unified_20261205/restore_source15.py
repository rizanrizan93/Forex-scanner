"""Recreate only the missing SOURCE15 binary inputs using the existing CP17 script."""
import argparse
import base64
import re
from pathlib import Path
import shutil
import subprocess

from run_replay import CANONICAL, HERE, SIGNALS, V7, digest, verify

PIN = "64f4b0a992ec99d2c441b7e804a39bff5e2e3e34"
FREEZE = "research/phase10m_10512_permanent_freeze"
TRANSFER = "research/standalone_alpha_search_20261130/NATIVE_PHASE_A_TAPES_AND_AUDIT.md"


def git_file(path):
    return subprocess.check_output(["git", "-C", str(HERE), "show", f"{PIN}:{path}"])


def restore(inputs, output):
    verify(inputs, CANONICAL)
    output = output.resolve()
    output.mkdir(parents=True)
    legacy = output / "legacy"
    freeze = legacy / "freeze10512"
    freeze.mkdir(parents=True)
    (legacy / "native_seed").mkdir()
    data = output / "november_research/data"
    data.mkdir(parents=True)
    (data / "corrected").symlink_to(inputs.resolve())
    for file in ("FREEZE_LOCK.json", "signal_generators.py"):
        (freeze / file).write_bytes(git_file(f"{FREEZE}/{file}"))
    pattern = r"^FILE (native_seed/base8400_symbol[01]\.bin\.gz) ([a-f0-9]{64})\n([\s\S]*?)\nEND$"
    matches = re.findall(pattern, git_file(TRANSFER).decode(), re.M)
    if len(matches) != 2:
        raise ValueError("Archived source verification references missing")
    for path, sha, record in matches:
        target = legacy / path
        target.write_bytes(base64.b64decode(record))
        if digest(target) != sha:
            raise ValueError(f"Archive verification reference mismatch: {path}")
    script = output / "cp17_source.py"
    shutil.copy2(V7 / "cp17/cp17_source.py", script)
    subprocess.run(["python3", "-u", str(script)], check=True)
    verify(output / "cp17_source", SIGNALS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("inputs", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    restore(args.inputs, args.output)
