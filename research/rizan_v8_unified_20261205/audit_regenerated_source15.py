"""Audit the frozen SOURCE15 and native financial prefixes after re-generation."""
from datetime import datetime
import argparse
import json
from pathlib import Path
import struct

from run_replay import SIGNALS, digest, verify
from validate_native import load, prefix_equal


def records_before(raw, date):
    minute = int(date.timestamp() // 60)
    return [raw[i:i+40] for i in range(0,len(raw),40) if struct.unpack_from("<q",raw,i)[0] < minute]


def audit_variant(reference, reference_dir, variant_dir, signals, boundary, compare, variant):
    data, receipt_sha = load(variant_dir)
    run = json.loads((variant_dir / "run.json").read_text())
    reference_run = json.loads((reference_dir / "run.json").read_text())
    controls = lambda case: {k:v for k,v in case["control_variables"].items() if k != "RESEARCH_CONFIGS"}
    baseline_profile = json.loads((reference_dir / "profile.json").read_text())
    comparison_profile = json.loads((variant_dir / "profile.json").read_text())
    if variant == "prefix":
        baseline_profile[0]["EndYear"] = 2020
    if (run["variant"] != variant or controls(run) != controls(reference_run) or
            comparison_profile != baseline_profile or any(run[key] != reference_run[key] for key in
            ("arm", "cost", "runtime_sha256"))):
        raise ValueError(f"Incomparable scenario in {variant_dir}")
    metadata = run["regenerated_source15"]
    tapes = {}
    for name in SIGNALS:
        new_file = variant_dir / "regenerated-source15" / name
        old, new = (signals/name).read_bytes(), new_file.read_bytes()
        wanted = records_before(old,boundary)
        if wanted != records_before(new,boundary):
            raise ValueError(f"Signal prefix differs in {variant} {name}")
        if (variant == "prefix" and len(wanted)*40 != len(new)) or old == new:
            raise ValueError(f"Variant not materialized correctly for {name}")
        if digest(new_file) != metadata["derived_signal_hashes"][name]["sha256"]:
            raise ValueError(f"Signal manifest mismatch for {name}")
        tapes[name] = {"prefix_rows":len(wanted),"full_rows":len(old)//40,
                       "regenerated_rows":len(new)//40,"full_tape_sha256":SIGNALS[name],
                       "regenerated_sha256":digest(new_file)}
    cash0 = reference["Summary"]["EndingBalance"]
    cash1 = data["Summary"]["EndingBalance"]
    return {"status":"PASS", "signal_boundary_utc":boundary.isoformat(),
            "financial_comparison_strictly_before_utc":compare.isoformat(),
            "signal_tapes":tapes, "financial_prefix":prefix_equal(reference,data,compare),
            "native_runtime_sha256":run["runtime_sha256"],"native_profile_sha256":run["profile_sha256"],
            "native_raw_receipt_sha256":receipt_sha, "runtime_market_inputs":run["runtime_inputs"],
            "canonical_end":cash0,"variant_end":cash1,"variant_end_differs":cash0!=cash1}


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for name in ("canonical","signals","prefix","shock","out"):
        p.add_argument(f"--{name}", type=Path, required=True)
    args=p.parse_args()
    verify(args.signals,SIGNALS)
    full,full_sha=load(args.canonical)
    reference_run=json.loads((args.canonical / "run.json").read_text())
    days=(("prefix","2021-01-01","2020-12-30"),("shock","2016-01-01","2015-12-30"))
    result={
        "status":"PASS_NATIVE_CAUSAL_MODEL_DIAGNOSTIC",
        "scope":f'{reference_run["arm"]} native cost {reference_run["cost"]}. Regenerates SOURCE15 and native strategy signals from altered or truncated data with frozen policies.',
        "limits":"Historical research parameter choices still require independent prospective validation and walk-forward optimization under a prospectively frozen selection policy.",
        "canonical_native_sha256":full_sha,
        "variants":{kind:audit_variant(full,args.canonical,getattr(args,kind),args.signals,
            datetime.fromisoformat(boundary+"T00:00:00+00:00"),
            datetime.fromisoformat(compare+"T00:00:00+00:00"),kind)
            for kind,boundary,compare in days}
    }
    if not result["variants"]["shock"]["variant_end_differs"]:
        raise ValueError("The shock does not change terminal wallet behavior")
    args.out.write_text(json.dumps(result,indent=2)+"\n")
