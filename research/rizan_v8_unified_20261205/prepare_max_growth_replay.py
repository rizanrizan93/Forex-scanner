"""Build the pinned V4 replay and optionally add the CP87 research-only overlay."""

import argparse
from pathlib import Path
import shutil
import subprocess

from apply_max_growth_replay import apply
from prepare_cp56 import git

WORKFLOW_PIN = "d25e7957e7399c9ad44722b072d4ed12cac994cf"
NATIVE_PIN = "03e574f523c4bf63ca42520a94472af1dc3130ad"
NATIVE = "research/fixed_basket_replication/native_baseline"
EXPECTED_TREE = "e8aa88fc892411818cd7cc7b59c09139671d8173"
EXPECTED_PATCH = "6bd8efa56393512430f563da4b541a7e0f10cc5a"


def extract(destination, ref, *paths):
    destination.mkdir()
    subprocess.run(["tar", "-xf", "-", "-C", str(destination)],
                   input=git("archive", ref, *paths), check=True)


def prepare(output, dotnet, control):
    original = git("rev-parse", f"{NATIVE_PIN}:{NATIVE}/original/native_replay").decode().strip()
    patch = git("rev-parse", f"{NATIVE_PIN}:{NATIVE}/native_v8_from_verified_original.patch").decode().strip()
    if (original, patch) != (EXPECTED_TREE, EXPECTED_PATCH):
        raise ValueError("Pinned V4 native source mismatch")
    output = output.resolve()
    output.mkdir()
    pinned = output / "pinned"
    extract(pinned, NATIVE_PIN, NATIVE, "research/profit_priority_20261130")
    workflow = output / "workflow"
    extract(workflow, WORKFLOW_PIN, "research")
    baseline = pinned / NATIVE
    native = output / "prepared"
    shutil.copytree(baseline / "original", native)
    with (baseline / "native_v8_from_verified_original.patch").open("rb") as patch_file:
        subprocess.run(["patch", "--batch", "--forward", "-d", str(native), "-p1"],
                       stdin=patch_file, check=True)
    scripts = [
        pinned / "research/profit_priority_20261130/apply_seed_buffer.py",
        workflow / "research/8962_phaseb_compounding_grid_20261201/apply_btc_h4_compress32.py",
        *(workflow / f"research/8962_adaptive_capacity_20261201/apply_{name}.py"
          for name in ("capacity_guard", "xau_swing", "shadow_router")),
        workflow / "research/8962_autonomous_intelligence_20261201/apply_adaptive_growth_brain.py",
        workflow / "research/8962_v3_native_integration_20261201/apply_v3_native_audit.py",
    ]
    for script in scripts:
        subprocess.run(["python3", str(script), str(native)], check=True)
    capacity = workflow / "research/8962_equity_capacity_v4_20261201"
    for filename in ("BrokerCapacity.cs", "SpeedCacheSelfTest.cs"):
        shutil.copy2(capacity / filename, native / "native_replay" / filename)
    subprocess.run(["python3", str(capacity / "apply_replay_speed_cache.py"), str(native)], check=True)
    replay = native / "native_replay/Replay.cs"
    text = replay.read_text()
    anchor = "V3SelfTest.Run();return;"
    if text.count(anchor) != 1:
        raise ValueError("Missing V4 speed self-test hook")
    replay.write_text(text.replace(anchor, "V3SelfTest.Run();SpeedCacheSelfTest.Run();return;"))
    if not control:
        apply(native)
    subprocess.run([str(dotnet.resolve()), "build", str(native / "native_replay/NovemberReplay.csproj"),
                   "-c", "Release", "-p:DefineConstants=REPLAY", "-o", str(output / "build")], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--dotnet", type=Path, required=True)
    parser.add_argument("--control", action="store_true")
    args = parser.parse_args()
    prepare(args.output, args.dotnet, args.control)
