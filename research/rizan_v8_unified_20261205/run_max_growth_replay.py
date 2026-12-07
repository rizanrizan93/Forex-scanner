"""Run one CP87 native diagnostic on the exact recovered 8962 inputs."""

import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess

from run_replay import CANONICAL, digest, verify

RECOVERED = {
    "profiles.json": "43663487973e76725a74bc03ee73c82b0b43adc033f7d5db6dd2905b1ca1a1d0",
    "seed/base8962_symbol0.bin": "44a46b8f7602a88ddad061d27f3e3fae6a6de5a0707e4cd841871b20500b6097",
    "seed/base8962_symbol1.bin": "d2509096badce916ad40d6d0a6d491e10a2e97e859934a219e2d46fa9f8c3343",
    "seed/gate_D1_756.txt": "2a98eb2f6e5adb00a2e7e292838b66afbe9a9abeefcea7a4e18b13e35ae74156",
}
CACHES = {
    "fresh_xau_tape.json": "be7347fa0faa699aac740e0dbfe46f798250bf1cf809a751fb0e1657e66e308e",
    "fresh_eur_tape.json": "a3ac1d202d1c881c0ae96423ef4cd3c089d54816a1e9b6b61cfcb21f959846d7",
}


def run(args):
    if not math.isfinite(args.growth_scale) or args.growth_scale <= 0 or (
            args.growth_scale != 1 and args.mode != "growth"):
        raise ValueError("An explicit positive risk scale is supported only for the preserved-seed growth arm")
    for scale in (args.xau_scale, args.eur_scale):
        if not math.isfinite(scale) or not 0 < scale <= 2 or (scale != 1 and args.mode != "sizing"):
            raise ValueError("CP89 symbol scales must be in (0, 2] and sizing-only")
    verify(args.inputs, CANONICAL)
    verify(args.donor, RECOVERED)
    output = args.output.resolve()
    verify(output.parent, CACHES)
    output.mkdir()
    profile = output / "profile.json"
    if args.mode == "control":
        shutil.copyfile(args.donor / "profiles.json", profile)
    elif args.mode == "sizing":
        profiles = json.loads((args.donor / "profiles.json").read_text())
        case = profiles[0]
        case["XauRisk"] *= args.xau_scale
        case["EurRisk"] *= args.eur_scale
        profile.write_text(json.dumps(profiles, indent=2) + "\n")
    else:
        profiles = json.loads((args.donor / "profiles.json").read_text())
        case = profiles[0]
        case["Id"] = f"CP87_8962_{args.mode.upper()}"
        case["BtcBatchOrders"] = 2_147_483_647
        case["BtcBatchMargin"] = 1
        scale = 1.25 if args.mode == "expand" else args.growth_scale
        case["XauRisk"] *= scale
        case["EurRisk"] *= scale
        profile.write_text(json.dumps(profiles, indent=2) + "\n")
    macro = output / "macro_off.json"
    macro.write_text("[]\n")
    env = {name: value for name, value in os.environ.items()
           if not name.startswith("RESEARCH_") and name not in
           {"ADAPTIVE_GUARD", "BTC_SIGNAL_CACHE", "XAU_START_UTC", "RIZAN_REPLAY_SLOW"}}
    env.update(
        BTC_INPUT=str((args.inputs / "BTCUSD_M1.csv").resolve()),
        MACRO_DATA=str(macro), RESEARCH_CONFIGS=str(profile), SEED_DATA=str((args.donor / "seed").resolve()),
        RESEARCH_PATH="B", RESEARCH_COST=str(args.cost),
        DOTNET_GCHeapHardLimit="0x100000000", DOTNET_gcServer="0", DOTNET_PROCESSOR_COUNT="2",
    )
    if args.mode != "control":
        env["RESEARCH_CP87_MAX_GROWTH"] = args.mode
    (output / "run.json").write_text(json.dumps({
        "mode": args.mode, "cost": args.cost, "path": "B", "inputs": CANONICAL, "seed": RECOVERED,
        "xau_scale": args.xau_scale, "eur_scale": args.eur_scale,
        "nominal_growth_risk_multiplier": 1.25 if args.mode == "expand" else args.growth_scale,
        "runtime_sha256": digest(args.runtime), "profile_sha256": digest(profile),
        "core_signal_caches": CACHES, "expected_cutoff_utc": "2026-11-13T03:00:00Z",
    }, indent=2) + "\n")
    command = [str(args.dotnet.resolve()), str(args.runtime.resolve()),
               str((args.inputs / "xau_2012_2026.csv").resolve()), str((args.inputs / "eur_2012_2026.csv").resolve()),
               str(output / "receipt.json"), "research", "2012", "2026"]
    with (output / "native.log").open("w") as log:
        process = subprocess.run(command, env=env, cwd=output, stdout=log, stderr=subprocess.STDOUT)
    (output / "exit_code").write_text(f"{process.returncode}\n")
    return process.returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("control", "growth", "full", "expand", "full-regime", "sizing"))
    parser.add_argument("cost", type=int, choices=(1, 2))
    parser.add_argument("--growth-scale", type=float, default=1,
                        help="Multiply the archived nominal XAU and EUR risk only after the original handoff")
    parser.add_argument("--xau-scale", type=float, default=1)
    parser.add_argument("--eur-scale", type=float, default=1)
    for option in ("inputs", "donor", "dotnet", "runtime", "output"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
