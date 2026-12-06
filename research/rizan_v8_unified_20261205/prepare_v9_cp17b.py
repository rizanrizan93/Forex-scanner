"""Rebuild the exact CP17B per-signal risk annotation without the old switch."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from run_replay import CANONICAL, SIGNALS, V7, digest, verify


def definitions():
    selector = V7 / "cp17/cp17b_seed.py"
    shadow = V7 / "cp12/cp12a_seed.py"
    text = selector.read_text()
    # Execute only definitions. The original main loop also copies an old handoff tape.
    begin = text.index("import collections")
    end = text.index("\nout=P/")
    definitions = text[begin:end].replace("P=Path(__file__).resolve().parent", "P=selector.parent")
    definitions = definitions.replace("(P/'cp12a_seed.py').read_text()", "shadow.read_text()")
    scope = {"Path": Path, "selector": selector, "shadow": shadow}
    exec(compile(definitions, str(selector), "exec"), scope)
    return scope, selector, shadow


def prepare(inputs, source, output):
    verify(inputs, CANONICAL)
    verify(source, SIGNALS)
    scope, selector, shadow = definitions()
    output.mkdir(parents=True)
    audit = {}
    for sid, name in enumerate(("eur", "xau")):
        columns = ["timestamp", "open", "high", "low"] + (["spread"] if sid else [])
        d = pd.read_csv(inputs / f"{name}_2012_2026.csv", usecols=columns,
                        parse_dates=["timestamp"], date_format="ISO8601").set_index("timestamp")
        if not d.index.is_monotonic_increasing or not d.index.is_unique:
            raise ValueError(f"Invalid source chronology for {name}")
        filename = f"source15_symbol{sid}.bin"
        q = np.fromfile(source / filename, dtype=scope["DT"])
        z, info = scope["choose"](q, d, sid)
        cutoff = pd.Timestamp("2016-01-01T00:00:00Z")
        before = q["t"] < cutoff.value // 60_000_000_000
        physical_prefix, _ = scope["choose"](q[before], d[d.index < cutoff], sid)
        if (not all(np.array_equal(q[k],z[k]) for k in q.dtype.names if k != "trend") or
            not np.array_equal(q["trend"]&255,z["trend"]&255) or
            physical_prefix.tobytes() != z[before].tobytes()):
            raise ValueError(f"CP17B geometries or physical prefix changed in {name}")
        z.tofile(output / filename)
        audit[filename] = {**info, "rows":len(z), "prefix_rows":len(physical_prefix),
                           "sha256":digest(output / filename)}
    if (sum(r["rows"] for r in audit.values()),sum(r["reduced"] for r in audit.values())) != (9343,3321):
        raise ValueError("Recovered CP17B annotation diverged from pinned receipt")
    result = {"canonical": CANONICAL, "original_source15":SIGNALS, "selector_sha256":digest(selector),
              "shadow_geometry_sha256":digest(shadow), "physical_prefix_exact":True,
              "tapes":audit}
    (output/"manifest.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for f in ("inputs","source15","output"):
        p.add_argument(f"--{f}", type=Path, required=True)
    args = p.parse_args()
    prepare(args.inputs,args.source15,args.output)
