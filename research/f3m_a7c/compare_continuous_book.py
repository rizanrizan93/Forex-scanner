#!/usr/bin/env python3
"""Compare a new continuous replay's original-format book to the frozen identity."""
import argparse
import gzip
import json
from itertools import product
from pathlib import Path
import sys

from qualify_medium import ARCHIVE, read_json, sha

sys.path.insert(0, str(ARCHIVE.parent / "cp220"))
from rebuild_f3_shadow_book import rebuild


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
    days, rebuilt = rebuild(receipts, 2012, 2026, args.output / "reconstructed-primary.csv")
    evidence = {"archived_sha256": original, "last_reconstruction_sha256": prior_reconstruction,
                "new_reconstruction_sha256": rebuilt, "common_days": days,
                "same_as_original": rebuilt == original,
                "same_as_last_reconstruction": rebuilt == prior_reconstruction,
                "donor_balance_parity": balances, "candidate_used_original_book": False}
    (args.output / "A8_CONTINUOUS_BOOK_COMPARISON.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
