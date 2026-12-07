"""Run a canonical paired-cost arm on the pinned CP56 build."""
import argparse
from datetime import date, timedelta
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

HERE = Path(__file__).resolve().parent
V7 = HERE.parent / "rizan_v7_20261204"
CANONICAL = {
    "xau_2012_2026.csv": "defcbd64ab625156f7594f8a357591bc3d2fea2a0e8deb4c9144ae88e4e8fea7",
    "eur_2012_2026.csv": "710f10ed97e709f48e284e79511981e4e85638deca6958a668908d6f418285c5",
    "BTCUSD_M1.csv": "9257332636450a0c93d20c45757016ae359feb208d7b91ac82fac173a64f8c51",
}
SIGNALS = {
    "source15_symbol0.bin": "ab539d07c2fcf38c41fffbed61850bbed838fdf99b4d3e4c62ddc234fcf19291",
    "source15_symbol1.bin": "a238f2ffbfcf28cd534e2ee385c2decb9293fe9ffabeb1d932fb83d9ba741207",
}
FROZEN_XAU_TAPE = "be7347fa0faa699aac740e0dbfe46f798250bf1cf809a751fb0e1657e66e308e"
CP17B_LEGACY_PROFILE = "3b1a1033f9531376d9bdbbed68bdb6eace876cdaad65bc125d2f234d273fdcab"
XAU_RECOVERY_ARMS = ("v9-xau-swing-hold", "v9-xau-displacement-full")
V4_SWING_ARMS = ("v9-v4-swing-calendar-free", "v9-v4-swing-original-router")
XAU_VINTAGE_ARMS = ("v9-xau-vintage-yield", "v9-xau-vintage-yield-news", "v9-xau-vintage-confirm")
ARMS = ("fixed", "adaptive", "persistent", "concurrent", "configuration", "fixed-recovery", "configuration-recovery", "configuration-mean", "xau-basket-fixed", "xau-basket-concurrent", "three-asset-basket", "fixed-headroom", "three-asset-headroom", "three-asset-regime", "three-asset-sizing", "three-asset-compound", "three-asset-eur", "three-asset-persistence", "growth-static08", "growth-fast10", "btc-recovered-low", "xau-matured-edge", "cross-module-rank", "drawdown-headroom", "rank-with-headroom", "r8-causal-sweep", "r8-qualified-rank", "rank-minlot-recovery", "rank-defensive-edge", "rank-xau-native-recovery", "rank-joint-budget", "rank-occupancy", "rank-cp51-compound", "rank-occupancy-only", "rank-pooled-regime", "rank-xau-downside-guard", "rank-v4-contract", "rank-v4-contract-risk", "rank-xau-intermarket", "rank-friction-aware", "v9-headroom", "v9-governor", "v9-unified-budget", "v9-evidence-recovery", "v9-fast-recovery", "v9-cp17b-donor", "v9-cp17b-native", "v9-10512-causal", "v9-xau-off-control", "v9-xau-qualified", "legacy") + V4_SWING_ARMS + XAU_RECOVERY_ARMS + XAU_VINTAGE_ARMS + ("v9-smc250", "v9-r12-growth", "v9-xau-d1-756-regime")


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def verify(directory, hashes):
    for name, expected in hashes.items():
        if digest(directory / name) != expected:
            raise ValueError(f"Hash mismatch for {name}")


TEST_CUT = b"2021-01-01"


def market_inputs(args):
    if args.variant == "canonical":
        return args.inputs
    shock_start = args.shock_start.isoformat().encode()
    shock_end = (args.shock_start + timedelta(days=7)).isoformat().encode()
    output = args.output / "inputs"
    output.mkdir()
    for name in CANONICAL:
        with (args.inputs / name).open("rb") as src, (output / name).open("wb") as dst:
            dst.write(next(src))
            for line in src:
                day = line[:10]
                if args.variant == "prefix" and day >= TEST_CUT:
                    break
                if args.variant == "shock" and shock_start <= day < shock_end:
                    fields = line.rstrip(b"\n").split(b",")
                    for i in range(1, 5):
                        fields[i] = format(float(fields[i]) * 1.10, ".12g").encode()
                    line = b",".join(fields) + b"\n"
                dst.write(line)
    return output


def run(args):
    verify(args.inputs, CANONICAL)
    verify(args.source15, SIGNALS)
    vintage_context_hash = None
    if args.xau_vintage_context:
        manifest_path = args.xau_vintage_context.with_suffix(".manifest.json")
        manifest = json.loads(manifest_path.read_text())
        vintage_context_hash = digest(args.xau_vintage_context)
        if (manifest["kind"] != "POINT_IN_TIME_INPUT_TRANSFORMATION_NOT_NATIVE"
                or manifest["output_sha256"] != vintage_context_hash
                or set(manifest["inputs_sha256"]) != {"DGS10", "DFII10"}):
            raise ValueError("Verify the source and output hashes for the vintage context")
        if args.variant == "canonical" and manifest["decision_sha256"] != FROZEN_XAU_TAPE:
            raise ValueError("A canonical vintage run requires the full verified incumbent tape")
        if args.arm == XAU_VINTAGE_ARMS[1] and not (
            manifest.get("news_sha256") and manifest.get("calendar_coverage_utc")):
            raise ValueError("This arm requires verified calendar input coverage")
    profile = json.loads((V7 / "cp17/source15/profile.json").read_text())
    if args.arm != "legacy":
        profile[0]["Id"] = "V8_SOURCE15_" + args.arm.upper()
        profile[0]["Seed"].update(SeedOnly=True, HandoffEquity=1e100)
    if args.cp90_neutral:
        profile[0]["Id"] = "CP90_NEUTRAL_" + args.cp90_neutral.upper()
        for row in profile[0]["Seed"]["Modules"]:
            row["Risk"] = 0
    if args.arm in ("rank-v4-contract", "rank-v4-contract-risk"):
        contract_data = json.loads((HERE / "CP50_ORIGINAL_V4_CONTRACTS.json").read_text())
        modules = profile[0]["Seed"]["Modules"]
        if modules != contract_data["source15"]:
            raise ValueError("Expected the preregistered source-aligned module contracts")
        source = {row["Id"]:row for row in contract_data["original_geometry_and_risk"]}
        fields = ("Sl","Tp","Hold","Risk") if args.arm == "rank-v4-contract-risk" else ("Sl","Tp","Hold")
        for row in modules:
            row.update({field:source[row["Id"]][field] for field in fields})
    if args.arm == "v9-r12-growth":
        recipe = json.loads((HERE/"V9_CP61_R12_GROWTH_RECIPE.json").read_text())
        profile[0].update(recipe["parameters"], EarlyRiskLimit=1e100)
    archived = None
    if args.archived_geometry:
        archived = json.loads((args.archived_geometry/"manifest.json").read_text())
        if (archived["canonical"] != CANONICAL or archived["original_source15"] != SIGNALS
                or not archived["physical_prefix_exact"]
                or sum(r["rows"] for r in archived["tapes"].values()) != 9343):
            raise ValueError("Expected the hashed original 10512 causal geometry transformation")
        verify(args.archived_geometry, {k:v["sha256"] for k,v in archived["tapes"].items()})
        profile[0]["Seed"]["Modules"] = [row["contract"] for row in archived["catalog"]]
    cp17b = None
    if args.cp17b_tape:
        cp17b = json.loads((args.cp17b_tape / "manifest.json").read_text())
        if (cp17b["canonical"] != CANONICAL or cp17b["original_source15"] != SIGNALS
                or not cp17b["physical_prefix_exact"]
                or sum(row["reduced"] for row in cp17b["tapes"].values()) != 3321):
            raise ValueError("Expected the exact CP17B annotation")
        verify(args.cp17b_tape, {k:v["sha256"] for k,v in cp17b["tapes"].items()})
        modules = profile[0]["Seed"]["Modules"]
        profile[0]["Seed"]["Modules"] = [
            dict(m, Id=1000 + 10*m["Id"] + r, Risk=r)
            for m in modules for r in range(m["Risk"]+1)]
    r8 = None
    if args.arm in ("r8-causal-sweep", "r8-qualified-rank"):
        manifest = json.loads((args.r8_tape / "manifest.json").read_text())
        r8 = args.r8_tape / "r8_eur_sweep.bin"
        if (digest(r8) != manifest["r8_tape_sha256"] or
                manifest["canonical_eur_sha256"] != CANONICAL["eur_2012_2026.csv"] or
                manifest["source15_eur_sha256"] != SIGNALS["source15_symbol0.bin"] or
                not manifest["prefix_exact"] or r8.stat().st_size % 40):
            raise ValueError("Expected the verified, causal R8 tape")
        profile[0]["Seed"]["Modules"].append({"Id": 17, "Sl": 2, "Tp": 3, "Hold": 3, "Risk": 3})
    smc250 = None
    if args.smc250_tape:
        manifest = json.loads((args.smc250_tape / "manifest.json").read_text())
        smc250 = args.smc250_tape / "v9_smc250_xau.bin"
        if (manifest["canonical_xau_sha256"] != CANONICAL["xau_2012_2026.csv"]
                or manifest["source15_xau_sha256"] != SIGNALS["source15_symbol1.bin"]
                or manifest["raw_sha256"] != "f85d51a3d5a86b0fa731f3d94b28e9f50715c0b9a7863259d2a3afdcc2985a58"
                or not manifest["physical_prefix_exact"]
                or manifest["rows"] != 531 or smc250.stat().st_size != 40 * manifest["rows"]
                or digest(smc250) != manifest["encoded_sha256"]):
            raise ValueError("Expected the exact V9 SMC250 raw donor")
        profile[0]["Seed"]["Modules"].append(manifest["contract"])
    if args.variant == "prefix":
        profile[0]["EndYear"] = 2020
    args.output.mkdir(parents=True)
    args.output = args.output.resolve()
    inputs = market_inputs(args)
    regenerated = None
    source_directory = args.archived_geometry or args.cp17b_tape or args.source15
    if args.regenerate_source15 or args.cp90_neutral:
        from regenerate_source15 import regenerate
        fixed = json.loads((HERE / "CP48_SOURCE15_FIXED_POLICY.json").read_text())
        if any(info["sha256"] != SIGNALS[name] for name, info in fixed["derived_signal_hashes"].items()):
            raise ValueError("Expected a fixed policy verified against the canonical SOURCE15 tapes")
        import pandas as pd
        cutoff = pd.Timestamp("2021-01-01T00:00:00Z" if args.variant == "prefix"
                              else "2026-11-13T03:00:00Z")
        source_directory = args.output / "regenerated-source15"
        policy = fixed["fixed_filter_flags"]
        if args.cp90_neutral:
            # No archived per-family filter choices; one rule for every configurable family.
            policy = {sid: {family: None if flag is None else args.cp90_neutral == "filtered"
                            for family, flag in families.items()} for sid, families in policy.items()}
        regenerated = regenerate(inputs, source_directory, policy, cutoff)
    seed = args.output / "seed"
    seed.mkdir()
    for symbol in (0, 1):
        source = source_directory / f"source15_symbol{symbol}.bin"
        target = seed / f"base40057_symbol{symbol}.bin"
        extra = r8 if symbol == 0 else smc250
        if args.variant != "prefix" and not extra:
            shutil.copyfile(source, target)
            continue
        sources = (source, extra) if extra else (source,)
        records = b"".join(item.read_bytes() for item in sources)
        if args.variant == "prefix":
            from datetime import datetime, timezone
            cut = datetime.fromisoformat(TEST_CUT.decode()).replace(tzinfo=timezone.utc)
            cut_minute = int(cut.timestamp() // 60)
            records = b"".join(records[i:i+40] for i in range(0, len(records), 40)
                               if struct.unpack_from("<q", records, i)[0] < cut_minute)
        target.write_bytes(records)
    (args.output / "profile.json").write_text(json.dumps(profile, indent=2) + "\n")
    if args.arm == "legacy" and cp17b and digest(args.output / "profile.json") != CP17B_LEGACY_PROFILE:
        raise ValueError("Legacy CP17B profile differs from the archived terminal")
    (args.output / "macro_off.json").write_text("[]\n")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("RESEARCH_") and key != "BTC_SIGNAL_CACHE"}
    env.update(
        BTC_INPUT=str((inputs / "BTCUSD_M1.csv").resolve()),
        MACRO_DATA=str(args.output / "macro_off.json"),
        RESEARCH_CONFIGS=str(args.output / "profile.json"),
        SEED_DATA=str(seed),
        RESEARCH_PATH=args.path,
        RESEARCH_COST=str(args.cost),
        DOTNET_GCHeapHardLimit="0x100000000",
        DOTNET_gcServer="0",
        DOTNET_PROCESSOR_COUNT="2",
        RESEARCH_BTC_H4_COMPRESS32="1",
        RESEARCH_XAU_H2_COMPRESS32="1",
        RESEARCH_XAU_H4_SWEEP16="1",
        RESEARCH_XAU_H4_TREND24="1",
        RESEARCH_SHADOW_ROUTER="1",
        RESEARCH_V3_SHADOW_AUDIT="0",
        RESEARCH_V5_FILL_GATE="1",
        RESEARCH_V5_SEED_SIZING="1",
        RESEARCH_V5_SEED_CAP="0.06",
        RESEARCH_V5_GROWTH_ENVELOPE="1",
        RESEARCH_V5_GROWTH_PROFILE="UNCAPPED40",
        RESEARCH_CP51_HYPER="1",
        RESEARCH_CP52_MODE="BOTH" if args.arm == "rank-cp51-compound" else "MARGIN_ONLY",
    )
    if args.arm != "legacy":
        env["RESEARCH_V8_UNIFIED"] = args.arm
    if args.cp90_neutral:
        env["RESEARCH_CP90_NEUTRAL_RISK"] = "1"
    if args.cp91_baskets:
        env["RESEARCH_CP91_BASKET_ADMISSION"] = args.cp91_baskets
    if args.arm in (*V4_SWING_ARMS, *XAU_RECOVERY_ARMS, "v9-r12-growth", "v9-xau-d1-756-regime"):
        env["RESEARCH_ROUTER_AUDIT_DIR"] = str(args.output / "router-audit")
    if args.xau_vintage_context:
        env["RESEARCH_XAU_VINTAGE_CONTEXT"] = str(args.xau_vintage_context.resolve())
    if args.xau_child_scaling:
        env["RESEARCH_XAU_CHILD_SCALING"] = args.xau_child_scaling
    if args.xau_protected_add:
        env["RESEARCH_XAU_PROTECTED_ADD"] = args.xau_protected_add
    if args.cp17b_native_budget:
        env["RESEARCH_CP17B_NATIVE_BUDGET"] = args.cp17b_native_budget
    if args.cp17b_xau_paired_loss:
        env["RESEARCH_CP17B_XAU_PAIRED_LOSS"] = "1"
    if args.cp78_xau_trace:
        env["RESEARCH_CP78_XAU_TRACE"] = "1"
    if args.cp79_xau_direction:
        env["RESEARCH_CP79_XAU_DIRECTION"] = "1"
    if args.cp80_seed_policy:
        env["RESEARCH_CP80_SEED_POLICY"] = args.cp80_seed_policy
    if args.cp80_loss_budget:
        env["RESEARCH_CP80_LOSS_BUDGET"] = args.cp80_loss_budget
    if args.cp81_xau_opportunity:
        env["RESEARCH_CP80_SEED_POLICY"] = "veto"
        env["RESEARCH_CP81_XAU_OPPORTUNITY"] = args.cp81_xau_opportunity
    if args.cp82_vintage_reroute:
        env["RESEARCH_CP80_SEED_POLICY"] = "veto"
        env["RESEARCH_CP82_VINTAGE_REROUTE"] = "1"
    if args.cp83_daily_quota:
        env["RESEARCH_CP80_SEED_POLICY"] = "veto"
        env["RESEARCH_CP83_DAILY_QUOTA"] = args.cp83_daily_quota
    if args.cp84_directional_veto:
        env["RESEARCH_CP80_SEED_POLICY"] = "veto"
        env["RESEARCH_CP84_DIRECTIONAL_VETO"] = "1"
    if args.cp85_minimum_headroom:
        env["RESEARCH_CP80_SEED_POLICY"] = "veto"
        env["RESEARCH_CP85_MINIMUM_HEADROOM"] = args.cp85_minimum_headroom
    if args.cp86_defensive_eur:
        env["RESEARCH_CP80_SEED_POLICY"] = "veto"
        env["RESEARCH_CP86_DEFENSIVE_EUR"] = "1"
    if args.wider_spread:
        env["RESEARCH_V8_SPREAD_X2"] = "1"
    if args.path_seed is not None:
        env["RESEARCH_V8_INTRAMINUTE_SEED"] = str(args.path_seed)
    command = [str(args.dotnet.resolve()), str(args.runtime.resolve()),
               str((inputs / "xau_2012_2026.csv").resolve()),
               str((inputs / "eur_2012_2026.csv").resolve()),
               str(args.output / "receipt.json"), "research", "2012", str(profile[0]["EndYear"])]
    recorded_arm = args.arm
    if args.cp90_neutral:
        recorded_arm = "cp90-neutral-" + args.cp90_neutral
    if args.cp91_baskets:
        recorded_arm = "cp91-" + args.cp91_baskets + "-" + args.cp90_neutral
    if args.xau_child_scaling:
        recorded_arm = f"v9-xau-children-{args.xau_child_scaling}"
    if args.xau_protected_add:
        recorded_arm = f"v9-xau-protected-{args.xau_protected_add}"
    if args.cp17b_native_budget:
        recorded_arm = f"v9-cp17b-budget-{args.cp17b_native_budget}"
    if args.cp17b_xau_paired_loss:
        recorded_arm = "v9-cp17b-xau-paired-loss"
    if args.cp79_xau_direction:
        recorded_arm = "v9-xau-volatile-direction"
    if args.cp80_seed_policy:
        recorded_arm = f"v9-cp17b-seed-{args.cp80_seed_policy}"
    if args.cp80_loss_budget:
        recorded_arm = f"v9-early-loss-budget-{args.cp80_loss_budget}"
    if args.cp81_xau_opportunity:
        recorded_arm = f"v9-xau-opportunity-{args.cp81_xau_opportunity}"
    if args.cp82_vintage_reroute:
        recorded_arm = "v9-xau-opportunity-vintage"
    if args.cp83_daily_quota:
        recorded_arm = f"v9-source15-quota-{args.cp83_daily_quota}"
    if args.cp84_directional_veto:
        recorded_arm = "v9-source15-directional-veto"
    if args.cp85_minimum_headroom:
        recorded_arm = f"v9-recovery-headroom-{args.cp85_minimum_headroom}"
    if args.cp86_defensive_eur:
        recorded_arm = "v9-defensive-eur-headroom"
    if args.arm == "legacy" and cp17b:
        recorded_arm = "legacy-cp17b-adaptive"
    (args.output / "run.json").write_text(json.dumps({
        "arm": recorded_arm,
        "cost": args.cost, "variant": args.variant,
        **({"base_arm": args.arm} if recorded_arm != args.arm else {}),
        **({"shock_start": args.shock_start.isoformat()} if args.variant == "shock" else {}),
        "runtime_sha256": digest(args.runtime),
        "runtime_inputs": {name: digest(inputs / name) for name in CANONICAL}
        if args.variant != "canonical" else CANONICAL,
        "profile_sha256": digest(args.output / "profile.json"), "inputs": CANONICAL,
        "source15": SIGNALS,
        **({"archived_geometry_manifest_sha256": digest(args.archived_geometry/"manifest.json")} if archived else {}),
        **({"cp17b_annotation_manifest_sha256": digest(args.cp17b_tape/"manifest.json")} if cp17b else {}),
        **({"regenerated_source15": regenerated} if regenerated else {}),
        **({"xau_vintage_context_sha256": vintage_context_hash,
            "xau_vintage_manifest_sha256": digest(manifest_path)} if vintage_context_hash else {}),
        **({"smc250_tape_sha256": digest(smc250),
            "augmented_seed_xau_sha256": digest(seed / "base40057_symbol1.bin")} if smc250 else {}),
        **({"r8_tape_sha256": digest(r8),
            "augmented_seed_sha256": digest(seed / "base40057_symbol0.bin")} if r8 else {}),
        "control_variables": {key: value for key, value in env.items() if key.startswith("RESEARCH_")},
    }, indent=2) + "\n")
    with (args.output / "native.log").open("w") as log:
        process = subprocess.run(command, env=env, cwd=args.output, stdout=log, stderr=subprocess.STDOUT)
    (args.output / "exit_code").write_text(f"{process.returncode}\n")
    return process.returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arm", choices=ARMS)
    parser.add_argument("cost", type=int, choices=(1, 2))
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--source15", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--dotnet", type=Path, required=True)
    parser.add_argument("--path", choices=("A", "B"), default="B")
    parser.add_argument("--path-seed", type=int,
                        help="Seed for experimental per-minute high/low order. Omit for canonical A/B.")
    parser.add_argument("--variant", choices=("canonical", "prefix", "shock"), default="canonical")
    parser.add_argument("--shock-start", type=date.fromisoformat,
                        default=date(2021, 1, 1), help="UTC date for the seven-day OHLC perturbation")
    parser.add_argument("--wider-spread", action="store_true", help="Opt-in native doubled quoted widths.")
    parser.add_argument("--regenerate-source15", action="store_true",
                        help="Regenerate the fixed SOURCE15 signals for a physical prefix or shock.")
    parser.add_argument("--cp91-baskets", choices=("fills", "evidence"),
                        help="CP90-only: count confirmed fills or permit mature positive-evidence expansion.")
    parser.add_argument("--cp90-neutral", choices=("raw", "filtered"),
                        help="Neutral seed risk prior, matured native risk selection, uniform signal filter; historical family pool.")
    parser.add_argument("--archived-geometry", type=Path, help="Preregistered normalized archive geometry tape")
    parser.add_argument("--cp17b-tape", type=Path, help="Pinned CP17B risk annotation produced by prepare_v9_cp17b.py")
    parser.add_argument("--smc250-tape", type=Path, help="Verified tape produced by prepare_v9_smc250.py")
    parser.add_argument("--r8-tape", type=Path, help="Directory produced by prepare_r8_sweep.py")
    parser.add_argument("--xau-vintage-context", type=Path, help="Verified point-in-time ALFRED context CSV")
    xau_experiments = parser.add_mutually_exclusive_group()
    xau_experiments.add_argument("--xau-child-scaling", choices=("capacity", "paired"),
                                 help="Preregistered CP63 child-capacity ablation")
    xau_experiments.add_argument("--xau-protected-add", choices=("protect", "scale"),
                                 help="Preregistered CP63 protected continuation ablation")
    xau_experiments.add_argument("--cp17b-native-budget", choices=("headroom", "full"),
                                 help="Preregistered CP76 growth sizing ablation on the CP56 donor")
    xau_experiments.add_argument("--cp17b-xau-paired-loss", action="store_true",
                                 help="Preregistered CP77 pooled paired loss veto on the CP56 donor")
    xau_experiments.add_argument("--cp78-xau-trace", action="store_true",
                                 help="Trace native XAU entry, allocation and volume on the CP56 donor")
    xau_experiments.add_argument("--cp79-xau-direction", action="store_true",
                                 help="Keep directional fallback visible in the high-volatility regime")
    xau_experiments.add_argument("--cp80-seed-policy", choices=("rank", "veto"),
                                 help="CP80 isolated settled SOURCE15 risk or loss-veto experiment")
    xau_experiments.add_argument("--cp80-loss-budget", choices=("seed", "shared"),
                                 help="Preregistered early drawdown loss-budget ablation")
    xau_experiments.add_argument("--cp81-xau-opportunity", choices=("route", "route-minimum"),
                                 help="Evidence-qualified XAU reroute on the CP80 veto control")
    xau_experiments.add_argument("--cp82-vintage-reroute", action="store_true",
                                 help="Retain a rejected incumbent XAU intent with contemporaneous yield evidence")
    xau_experiments.add_argument("--cp83-daily-quota", choices=("fills", "off"),
                                 help="Count fills toward the SOURCE15 quota or remove the daily quota on CP80 veto")
    xau_experiments.add_argument("--cp84-directional-veto", action="store_true",
                                 help="Restore CP80-vetoed SOURCE15 directions with mature paired evidence")
    xau_experiments.add_argument("--cp85-minimum-headroom", choices=("floor", "reserve"),
                                 help="Evidence-qualified minimum-order recovery during defensive drawdown")
    xau_experiments.add_argument("--cp86-defensive-eur", action="store_true",
                                 help="Preserve defensive headroom on EUR losses across both cost assumptions")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.cp91_baskets and not args.cp90_neutral:
        parser.error("CP91 requires CP90 neutral mode")
    if args.cp90_neutral and (args.arm != "rank-friction-aware" or args.regenerate_source15
            or args.archived_geometry or args.cp17b_tape or args.r8_tape or args.smc250_tape
            or args.xau_vintage_context or args.xau_child_scaling or args.xau_protected_add):
        parser.error("CP90 requires isolated rank-friction-aware arm")
    if (args.xau_child_scaling or args.xau_protected_add) and args.arm != "v9-xau-displacement-full":
        parser.error("XAU sizing modifiers require the CP63 v9-xau-displacement-full control")
    if (args.arm in ("r8-causal-sweep", "r8-qualified-rank")) != bool(args.r8_tape):
        parser.error("--r8-tape is required only for the R8 arms")
    if (args.arm == "v9-smc250") != bool(args.smc250_tape):
        parser.error("--smc250-tape is required only by v9-smc250")
    if (args.arm in XAU_VINTAGE_ARMS or args.cp82_vintage_reroute) != bool(args.xau_vintage_context):
        parser.error("--xau-vintage-context is required only by the vintage arms")
    if args.wider_spread and (args.cost != 2 or args.arm == "legacy"):
        parser.error("Wider modeled spread is registered for the unified cost-2 scenario")
    cp17b_arms = ("v9-cp17b-donor", "v9-cp17b-native")
    if (args.arm in cp17b_arms and not args.cp17b_tape
            or args.cp17b_tape and args.arm not in (*cp17b_arms, "legacy")):
        parser.error("--cp17b-tape is required for the V9 donor arms and optional for the legacy control")
    if args.arm == "legacy" and args.cp17b_tape and (args.variant != "canonical" or args.path != "B"):
        parser.error("The legacy CP17B attribution control requires canonical path B")
    if (args.cp17b_native_budget or args.cp17b_xau_paired_loss or args.cp78_xau_trace
            or args.cp79_xau_direction or args.cp80_seed_policy or args.cp80_loss_budget
            or args.cp81_xau_opportunity or args.cp82_vintage_reroute
            or args.cp83_daily_quota or args.cp84_directional_veto
            or args.cp85_minimum_headroom or args.cp86_defensive_eur) and args.arm != "v9-cp17b-donor":
        parser.error("CP17B modifiers require the CP56 donor control")
    if (args.arm == "v9-10512-causal") != bool(args.archived_geometry):
        parser.error("--archived-geometry belongs to the preregistered V9 geometry arm")
    if args.regenerate_source15 and (args.cp17b_tape or args.archived_geometry):
        parser.error("Donor tape variants require independent regeneration of the CP17B annotation")
    if args.regenerate_source15 and (args.variant == "canonical" or args.r8_tape):
        parser.error("Source regeneration applies to SOURCE15-only physical variants")
    if args.path_seed is not None and (args.arm == "legacy" or not 0 <= args.path_seed < 2**64):
        parser.error("--path-seed requires a unified arm and an unsigned 64-bit integer")
    raise SystemExit(run(args))
