"""Distinguish archived research balances and target fields from qualifying receipts."""

import argparse
from collections import defaultdict
import csv
import hashlib
from io import StringIO
import json
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[2]
TARGET = 10_000_000_000
KEY = re.compile(r"(ending|terminal|final|full|end).*(balance|equity|nav)|"
                 r"(balance|equity|nav).*(ending|terminal|final|full|end)|^(balance|end)$",re.I)
V4 = "cf614945f66a515cdf964b294b068dad2a2ce08c"
V4_AUDIT = "research/8962_equity_capacity_v4_20261201/SESSION_RESUME_TERMINAL_AUDIT_CHECKPOINT.json"
LEGACY_NATIVE_TABLE = "research/v8_native_10b/NATIVE_RESULTS_V8.csv"


def git(*args):
    return subprocess.check_output(["git","-C",str(ROOT),*args])


def find(node, path=()):
    if isinstance(node,list):
        for index,row in enumerate(node):
            yield from find(row,(*path,str(index)))
    if isinstance(node,dict):
        for key,value in node.items():
            parts = (*path,key)
            if isinstance(value,(int,float)) and value>=TARGET and KEY.search(key):
                yield "/".join(parts),value
            elif isinstance(value,(list,dict)):
                yield from find(value,parts)


def classify(field, status):
    if "target" in field.casefold():
        return "CONFIGURED_TARGET"
    if "CONDITIONAL" in status and "NOT_NATIVE" in status:
        return "CONDITIONAL_LEDGER_PROJECTION"
    if "NOT_NATIVE" in status or "SCREENING_ONLY" in status:
        return "FIXED_LEDGER_SCREENING"
    return "REQUIRES_RAW_RECEIPT_REVIEW"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    files = git("ls-tree","-r","-z","--name-only",args.checkpoint,"research").decode().split("\0")
    groups = []
    invalid = []
    examined = 0
    for path in sorted(p for p in files if p.endswith(".json")):
        source = git("show",f"{args.checkpoint}:{path}")
        try:
            document = json.loads(source.decode("utf-8-sig"))
        except (UnicodeError,json.JSONDecodeError):
            invalid.append(path)
            continue
        examined += 1
        status = document.get("status","") if isinstance(document,dict) else ""
        statuses = defaultdict(list)
        for field,value in find(document):
            statuses[classify(field,status)].append((field,value))
        for classification,rows in sorted(statuses.items()):
            highest = max(rows,key=lambda item:item[1])
            groups.append(dict(path=path,source_sha256=hashlib.sha256(source).hexdigest(),status=status,
                               classification=classification,matching_fields=len(rows),highest=highest))
    v4 = json.loads(git("show",f"{V4}:{V4_AUDIT}"))["verified_archived_full"]
    table = git("show",f"{args.checkpoint}:{LEGACY_NATIVE_TABLE}")
    rows = list(csv.DictReader(StringIO(table.decode("utf-8-sig"))))
    top = max(rows,key=lambda row:float(row["EndingUSD"]))
    result = {"scope":"Tracked research JSON in the specified checkpoint. Recognized terminal balance fields and target literals only. Raw and archived replay branches are not counted as a complete universe.",
              "checkpoint_tree":git("rev-parse",args.checkpoint+"^{tree}").decode().strip(),"target_usd":TARGET,
              "parsed_json":examined,"unreadable_json":invalid,"matching_fields":sum(r["matching_fields"] for r in groups),
              "groups":groups,"archived_v4":{"source_commit":V4,"source_file":V4_AUDIT,"paired_audit":v4,
                                             "qualification":"Archived native benchmark with both Monte Carlo P95 above 60%."},
              "legacy_v8_companion_table":{"path":LEGACY_NATIVE_TABLE,"source_sha256":hashlib.sha256(table).hexdigest(),
                "rows":len(rows),"highest_finished":top,
                "target_passes":sum(float(row["EndingUSD"])>=TARGET for row in rows),
                "reason":"The companion JSON includes captured output truncation text and is not valid JSON."}}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(f"{examined} parsed files, {result['matching_fields']} matched fields, {len(invalid)} unreadable")


if __name__ == "__main__":
    main()
