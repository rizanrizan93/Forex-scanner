#!/usr/bin/env python3
"""Audit F4F hurdle at frozen native switch states; NOT a counterfactual replay."""
import argparse
import bisect
import gzip
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path


def utc(value):
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


def audit(receipt, accepted):
    digest = hashlib.sha256(receipt.read_bytes()).hexdigest()
    a = json.loads(accepted.read_text())
    if digest != a["receipt_sha256"]:
        raise ValueError("receipt hash mismatch")
    with gzip.open(receipt, "rt") as stream:
        r = json.load(stream)
    s = r["Summary"]
    if (s["TotalContributions"] != 100 or r["CashFlows"] or
            s["cfg"]["Leverage"] != 200 or s["cfg"]["Adverse"] or
            s["EndingBalance"] != a["balance"]):
        raise ValueError("unexpected wallet or accepted balance")
    switches = r["CP220F"]["Switches"]
    times = [utc(x["At"]) for x in switches]
    if times != sorted(times):
        raise ValueError("switch chronology")
    buckets = [[] for _ in range(len(times)+1)]
    for basket in r["Ledger"]:
        buckets[bisect.bisect_right(times, utc(basket["Entry"]))].append(basket)
    rows = []
    for i, x in enumerate(switches):
        inc, chal = [next(e for e in x["Evidence"] if e["Mode"] == m)
                     for m in (x["From"], x["To"])]
        if any(not 0 <= e["DD"] < 1 for e in (inc, chal)):
            raise ValueError("invalid DD")
        if any(utc(e["Known"]) >= utc(x["At"]) for e in (inc, chal)):
            raise ValueError("noncausal evidence timestamp")
        edge = min(chal["N"]-inc["N"], chal["S"]-inc["S"])
        hurdle = .025 + max(0, math.log((1-inc["DD"])/(1-chal["DD"])))
        rows.append({
            "at": x["At"], "from": x["From"], "to": x["To"],
            "wallet": x["Wallet"], "cross_wallet_pair": x.get("CrossWalletPair"),
            "paired_edge": edge, "required_f4f": hurdle,
            "would_block_at_logged_state": edge <= hurdle,
            "incumbent": inc, "challenger": chal,
            "subsequent_realized_pnl_in_original_path": sum(b["Pnl"] for b in buckets[i+1]),
            "subsequent_baskets_in_original_path": len(buckets[i+1]),
        })
    return {
        "classification": "STATIC_LOGGED_STATE_DIAGNOSTIC_NOT_COUNTERFACTUAL_REPLAY",
        "receipt_sha256": digest, "identity": a["identity"], "balance": s["EndingBalance"],
        "switches": rows, "blocked_count": sum(x["would_block_at_logged_state"] for x in rows),
        "warning": "Later states change if an earlier switch changes. Subsequent PnL is descriptive, not causal or a projected result."
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--accepted", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    result = audit(args.receipt, args.accepted)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["identity"]["start"], result["identity"]["cost"],
          result["blocked_count"], "/", len(result["switches"]))
