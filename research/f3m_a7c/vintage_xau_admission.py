"""Recreate XAU directional flags using the existing strictly prior CP68 yield state."""
from datetime import datetime
import json
from pathlib import Path
import sys

V9 = Path(__file__).resolve().parents[1] / "rizan_v8_unified_20261205"
sys.path.insert(0, str(V9))
from prepare_v9_xau_point_in_time import apply_legacy_observation_floor, load_vintages, YieldState


def rewrite(source, destination, archive, verify):
    manifest = json.loads((V9 / "V9_CP68_ALFRED_SOURCE_MANIFEST.json").read_text())
    states = {}
    hashes = {}
    for name in ("DFII10", "DGS10"):
        path = archive / f"{name}.json"
        hashes[name] = verify(path, manifest["series"][name]["sha256"])
        vintage = load_vintages(json.loads(path.read_text()))
        states[name] = YieldState(apply_legacy_observation_floor(vintage))

    rows = changed = unknown_buy = unknown_sell = 0
    with source.open("rb") as stream, destination.open("xb") as output:
        header = next(stream)
        if header.rstrip() != b"timestamp,open,high,low,close,spread,roll,buy_ok,sell_ok":
            raise ValueError("Unexpected archived XAU M1 schema")
        output.write(header)
        previous = None
        for line in stream:
            prefix, old_buy, old_sell = line.rsplit(b",", 2)
            at = datetime.fromisoformat(prefix.split(b",", 1)[0].decode("ascii"))
            if at.utcoffset() is None or at.utcoffset().total_seconds() != 0 or (previous is not None and at <= previous):
                raise ValueError("XAU input must be strictly chronological UTC")
            previous = at
            buy, sell = states["DFII10"].direction(at), states["DGS10"].direction(at)
            unknown_buy += buy is None
            unknown_sell += sell is None
            encoded = b"1" if buy is not None and buy[0] <= 0 else b"0", b"1" if sell is not None and sell[0] >= 0 else b"0"
            changed += encoded != (old_buy, old_sell.rstrip())
            output.write(b",".join((prefix, *encoded)) + b"\n")
            rows += 1
    return {"source_sha256": hashes, "rows": rows, "changed_rows": changed,
            "missing_real_yield": unknown_buy, "missing_nominal_yield": unknown_sell,
            "availability": "Strictly prior vintage release after conservative New York midnight and legacy two-business-day observation floor",
            "uses_news_calendar": False}
