"""Materialize pinned native source using the archived CP56 workflow recipe."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import textwrap

HERE = Path(__file__).resolve().parent
DONOR = "46c0a465414748ca221b7886e19253bac311bfc0"
BASELINE = "5b1579ca6ac87adbbb67691cba4d32ea6ee2cdfe"
PINNED = "03e574f523c4bf63ca42520a94472af1dc3130ad"
WORKFLOW = ".github/workflows/rizan-v5-cp56-history-cursor.yml"
ORIGINAL = "research/fixed_basket_replication/native_baseline/original/native_replay"
EXPECTED_TREE = "e8aa88fc892411818cd7cc7b59c09139671d8173"


def git(*args):
    return subprocess.check_output(["git", "-C", str(HERE.parents[1]), *args])


def prepare(output, dotnet, overlay):
    for ref in (DONOR, BASELINE, PINNED):
        git("cat-file", "-e", ref + "^{commit}")
    if git("rev-parse", f"{PINNED}:{ORIGINAL}").decode().strip() != EXPECTED_TREE:
        raise ValueError("Pinned source tree mismatch")
    output = output.resolve()
    output.mkdir(parents=True)
    for name, ref, paths in (
        ("donor", DONOR, ["research/rizan_v5_20261202", "research/8962_equity_capacity_v4_20261201/PhaseASeedSource"]),
        ("baseline", BASELINE, ["research"]),
        ("pinned-runtime", PINNED, ["research/fixed_basket_replication/native_baseline", "research/profit_priority_20261130"]),
    ):
        destination = output / name
        destination.mkdir()
        subprocess.run(["tar", "-xf", "-", "-C", str(destination)], input=git("archive", ref, *paths), check=True)
    donor = output / "donor"
    for name in ("baseline", "pinned-runtime"):
        (donor / name).symlink_to(output / name)
    workflow = git("show", f"{DONOR}:{WORKFLOW}").decode()
    recipe = textwrap.dedent(workflow.split("        run: |\n", 1)[1].split("      - uses: actions/upload-artifact", 1)[0])
    recipe = recipe.split("dotnet run --project", 1)[0]
    # The pin is verified against Git above. The archived files are unpacked outside Git.
    recipe = "\n".join(line for line in recipe.splitlines() if "rev-parse HEAD:" not in line)
    recipe = recipe.replace('work="$(mktemp -d)"', 'work="$RUNNER_TEMP/prepared"\nmkdir "$work"')
    subprocess.run(["bash", "-c", recipe],
                   env=dict(os.environ, GITHUB_WORKSPACE=str(donor), RUNNER_TEMP=str(output)), check=True)
    native = output / "prepared"
    if overlay:
        subprocess.run(["python3", str(HERE / "apply_unified.py"), str(native)], check=True)
    command = [str(dotnet.resolve()), "build", str(native / "native_replay/NovemberReplay.csproj"),
               "-c", "Release", "-p:DefineConstants=REPLAY", "-o", str(output / "build")]
    print(shlex.join(command), flush=True)
    subprocess.run(command, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--dotnet", required=True, type=Path)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    prepare(args.output, args.dotnet, not args.baseline)
