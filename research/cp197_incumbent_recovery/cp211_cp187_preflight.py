#!/usr/bin/env python3
"""Research preflight for the protected original CP187. Never submits orders."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

DLL_SHA = "6d5703692de7c1458f3045ade47f29b3bd734fb7d869bc0b6e57617afc39d8f7"
REF_SHA = "87d517dcaf8f333d5dd68d85f835b0a1ffdd1edac5332bca9d205ead594b1049"
REF_ROWS = 2745

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def utc(s):
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("timestamp lacks timezone")
    return t.astimezone(dt.timezone.utc)

def check_reference(path):
    if digest(path) != REF_SHA:
        raise ValueError("CP187_REFERENCE_HASH_MISMATCH")
    seen = set()
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = csv.reader(f)
        header = next(rows)
        if len(header) != 8:
            raise ValueError("CP187_BAD_HEADER")
        for v in rows:
            if len(v) != 8:
                raise ValueError("CP187_BAD_ROW")
            donor, at, symbol, side, known, normal, stress, _ = v
            at, known = utc(at), utc(known)
            side, normal, stress = int(side), float(normal), float(stress)
            if donor not in ("S", "G") or side not in (-1, 1) or known < at:
                raise ValueError("CP187_INVALID_REFERENCE")
            if not all(math.isfinite(x) and x > -1 for x in (normal, stress)):
                raise ValueError("CP187_INVALID_RETURN")
            key = (donor, at, symbol, side)
            if key in seen:
                raise ValueError("CP187_DUPLICATE_REFERENCE")
            seen.add(key)
    if len(seen) != REF_ROWS:
        raise ValueError("CP187_REFERENCE_COUNT_MISMATCH")
    return len(seen)

def preflight(runtime, reference):
    result = dict(donor="CP187", eligible_for_exact_research_replay=False,
                  live_qualified=False, reasons=[])
    if not runtime.is_file() or digest(runtime) != DLL_SHA:
        result["reasons"].append("CP187_RUNTIME_HASH_MISMATCH_OR_MISSING")
    if reference is None or not reference.is_file():
        result["reasons"].append("CP187_REFERENCE_MISSING")
    else:
        try:
            result["reference_rows"] = check_reference(reference)
        except (ValueError, OSError, StopIteration) as e:
            result["reasons"].append(str(e))
    result["eligible_for_exact_research_replay"] = not result["reasons"]
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime-dll", required=True, type=Path)
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    result = preflight(args.runtime_dll, args.reference)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["eligible_for_exact_research_replay"] else 2)
