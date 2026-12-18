#!/usr/bin/env python3
"""Compare a new continuous replay's original-format book to the frozen identity."""
import argparse
import csv
import gzip
import hashlib
import json
from itertools import permutations, product
from pathlib import Path
import sys

from qualify_medium import ARCHIVE, read_json, sha

sys.path.insert(0, str(ARCHIVE.parent / "cp220"))
from rebuild_f3_shadow_book import rebuild


def recover_serialization(source, target, expected):
    """Consider CSV conventions from the F3/F4 history without changing any marks."""
    with source.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    headers = ("at,donor,cohort,normal,stress", "at,mode,quality,normal,stress",
               "at,mode,cohort,normal,stress", "at,donor,quality,normal,stress")
    times = {"offset": lambda at: at, "zulu": lambda at: at.replace("+00:00", "Z"),
             "space": lambda at: at.replace("T", " ")}
    decimals = {"source": lambda value: value, "general17": lambda value: format(float(value), ".17g"),
                "shortest": lambda value: str(int(float(value))) if float(value).is_integer() else value}
    serialized = {
        (time_label, num_label): {
            (row["at"], row["donor"]): ",".join((to_time(row["at"]), row["donor"], row["cohort"],
                                                to_number(row["normal"]), to_number(row["stress"])))
            for row in rows
        }
        for (time_label, to_time), (num_label, to_number) in product(times.items(), decimals.items())
    }
    timestamp_keys = sorted({row["at"] for row in rows})
    attempts = 0
    for donors in permutations("IXM"):
        for ordering in ("time_first", "donor_first"):
            outer = product(timestamp_keys, donors) if ordering == "time_first" else (
                (at, donor) for donor, at in product(donors, timestamp_keys))
            keys = list(outer)
            for (time_label, num_label), values in serialized.items():
                for line_end in ("\n", "\r\n"):
                    data = line_end.join(values[key] for key in keys).encode("ascii")
                    for header, bom, trailing in product(headers, (b"", b"\xef\xbb\xbf"), (False, True)):
                        prefix = bom + (header + line_end).encode("ascii")
                        checksum = hashlib.sha256(prefix)
                        checksum.update(data)
                        suffix = line_end.encode("ascii") if trailing else b""
                        checksum.update(suffix)
                        attempts += 1
                        if checksum.hexdigest() == expected:
                            target.write_bytes(prefix + data + suffix)
                            return {"attempts": attempts, "matched": True, "header": header,
                                    "timestamp": time_label, "numeric": num_label, "ordering": ordering,
                                    "donors": donors, "line_end": repr(line_end),
                                    "bom": bool(bom), "trailing_newline": trailing}
    return {"attempts": attempts, "matched": False}


def main(args):
    run = read_json(args.run / "MEDIUM_HISTORICAL_PILOT.json")
    if not run["continuous"] or run["start"] != 2012:
        raise ValueError("Require the completed 2012–2026 continuous replay")
    archive = read_json(ARCHIVE / "F3_MEDIUM_MATRIX_30_ROLLING_TERMINAL_20261217.json")
    original = archive["continuous_book"]["archived_sha256"]
    prior_reconstruction = archive["continuous_book"]["reconstructed_sha256"]
    receipts = {}
    balances = {}
    for mode, cost in product("IXM", (1, 2)):
        path = args.run / "receipts" / f"{mode}-100-{cost}.json.gz"
        with gzip.open(path, "rt") as stream:
            summary = json.load(stream)["Summary"]
        reference = archive["continuous_references"][mode]["normal" if cost == 1 else "stress"]
        balances[f"{mode}/{cost}"] = {"native": summary["EndingBalance"], "archived": reference,
                                      "exact": summary["EndingBalance"] == reference}
        receipts[mode, cost] = (path, sha(path))
    reconstructed = args.output / "reconstructed-primary.csv"
    days, rebuilt = rebuild(receipts, 2012, 2026, reconstructed)
    serialization = (None if rebuilt == original else recover_serialization(
        reconstructed, args.output / "original-primary-exact.csv", original))
    evidence = {"archived_sha256": original, "last_reconstruction_sha256": prior_reconstruction,
                "new_reconstruction_sha256": rebuilt, "common_days": days,
                "same_as_original": rebuilt == original,
                "original_bytes_recovered": rebuilt == original or bool(serialization and serialization["matched"]),
                "same_as_last_reconstruction": rebuilt == prior_reconstruction,
                "original_csv_serialization_probe": serialization,
                "donor_balance_parity": balances, "candidate_used_original_book": False}
    (args.output / "A8_CONTINUOUS_BOOK_COMPARISON.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
