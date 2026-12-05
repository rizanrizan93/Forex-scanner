"""Compare order, cash and sampled equity prefixes from separate native runs."""
import argparse
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path

FIELDS = {"OrderLedger": "ClosingTime", "CashLedger": "At", "EquityCurve": "At"}


def load(directory):
    raw, = directory.glob("*.json.gz")
    if int((directory / "exit_code").read_text()) != 0:
        raise ValueError(f"Non-terminal run {directory}")
    with raw.open("rb") as binary, gzip.open(raw, "rt") as file:
        sha = hashlib.file_digest(binary, "sha256").hexdigest()
        return json.load(file), sha


def prefix_equal(left, right, cutoff):
    result = {}
    for name, field in FIELDS.items():
        a = [item for item in left[name] if datetime.fromisoformat(item[field]) < cutoff]
        b = [item for item in right[name] if datetime.fromisoformat(item[field]) < cutoff]
        if a != b or not a:
            raise ValueError(f"{name} prefix mismatch, {len(a)} vs {len(b)}")
        result[name] = len(a)
    return result


if __name__ == "__main__":
    opt = argparse.ArgumentParser()
    for name in ("full", "prefix", "shock", "baseline", "overlay", "output"):
        opt.add_argument(f"--{name}", required=True, type=Path)
    opt.add_argument("--compare-through", default="2020-12-30T00:00:00+00:00")
    args = opt.parse_args()
    cutoff = datetime.fromisoformat(args.compare_through)
    full, full_sha = load(args.full)
    prefix, prefix_sha = load(args.prefix)
    shock, shock_sha = load(args.shock)
    baseline, baseline_sha = load(args.baseline)
    overlay, overlay_sha = load(args.overlay)
    if baseline != overlay:
        raise ValueError("Legacy disabled-control receipt differs")
    run_data = {name: json.loads(getattr(args, name).joinpath("run.json").read_text())
                for name in ("full", "prefix", "shock", "baseline", "overlay")}
    text = {
        "compared_strictly_before_utc": cutoff.isoformat(),
        "physical_market_and_tape_prefix": prefix_equal(full, prefix, cutoff),
        "future_market_ohlc_perturbation_source15_tape_held_constant": prefix_equal(full, shock, cutoff),
        "disabled_control_complete_native_receipt_equal": True,
        "disabled_control_baskets": baseline["Summary"]["Baskets"],
        "disabled_control_ending_balance": baseline["Summary"]["EndingBalance"],
        "replay_cutoffs": [v["Summary"]["ActualCutoff"] for v in (full, prefix, shock, baseline, overlay)],
        "native_receipt_sha256": dict(full=full_sha, prefix=prefix_sha, shock=shock_sha,
                                      baseline=baseline_sha, overlay=overlay_sha),
        "runs": run_data,
    }
    args.output.write_text(json.dumps(text, indent=2) + "\n")
