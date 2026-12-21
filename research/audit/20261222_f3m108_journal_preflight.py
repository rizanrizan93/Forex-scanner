# Verified source: F3M v1.0.8 checkpoint from artifact 17397029875.
# RizanF3MediumRobot.Restore groups market events and recorded results,
# then runs Apply on each event. BROKER_OUTCOME_MISSING is raised if
# native replay reaches Transaction without a matching stored outcome.
# Claims precede local broker guard checks, so a claim is not a broker submission.
# This tool only checks chronology and receipt pairing, not native parity.
# Input must be an authorized offline copy of one journal stream with
# explicit sequence, Kind and Data; normalize identifiers consistently.
# Do not publish the production input or use this as an order adapter.
"""Offline structural checks for a bounded, anonymized F3M v4 journal copy.
   Does not run the strategy or call cTrader."""
import argparse
import json

def assess(rows, watermark):
    frozen = [r for r in rows if r["sequence"] <= watermark]
    seq = [r["sequence"] for r in frozen]
    if not seq or seq[-1] != watermark or seq != list(range(seq[0], watermark+1)):
        return {"status":"INPUT_INCOMPLETE"}
    boot = False
    event = False
    intents = []
    outcomes = []
    blocks = 0
    for r in frozen:
        k = r["Kind"]
        d = r["Data"]
        if k == "Ready":
            if boot:
                return {"status":"DUPLICATE_READY"}
            boot = True
        elif k == "Event":
            if intents != outcomes:
                return {"status":"UNRECONCILED_BEFORE_NEXT_EVENT","at":r["sequence"]}
            if not boot:
                return {"status":"REPLAY_BASELINE_MISSING"}
            event = True
            intents.clear()
            outcomes.clear()
        elif k in ("Claim", "Result", "PaperReceipt"):
            if not event:
                return {"status":"RECEIPT_WITHOUT_EVENT"}
            if k == "PaperReceipt":
                continue
            req = d.get("Request")
            if not req:
                return {"status":"MISSING_REQUEST_ID"}
            if k == "Claim":
                intents.append(req)
            else:
                if len(outcomes)>=len(intents) or req != intents[len(outcomes)]:
                    return {"status":"REQUEST_RESULT_MISMATCH","at":r["sequence"]}
                outcomes.append(req)
                # Claim is recorded *before* these Robot admission checks.
                blocks += d.get("Error") in {
                    "ORDER_NOT_AUTHORIZED","BROKER_QUOTE_INVALID_OR_STALE",
                    "BROKER_VOLUME_OR_PROTECTION_INVALID","BROKER_MARGIN_OVER_50_PERCENT"
                }
    if not boot:
        return {"status":"REPLAY_BASELINE_MISSING"}
    return {"status":"JOURNAL_STRUCTURAL_ONLY" if intents==outcomes else "CLAIM_WITHOUT_RESULT_AT_CUTOFF",
            "local_guard_results":blocks, "eligibility":"UNKNOWN_NO_NATIVE_REPLAY"}

def test():
    def r(s,k,**data): return dict(sequence=s,Kind=k,Data=data)
    p=[r(1,"Header"),r(2,"Bootstrap"),r(3,"Ready"),r(4,"Event"),r(5,"Claim",Request="A")]
    assert assess(p,4)["status"]=="JOURNAL_STRUCTURAL_ONLY"
    assert assess(p+[r(6,"Result",Request="A")],5)["status"]=="CLAIM_WITHOUT_RESULT_AT_CUTOFF"
    assert assess(p+[r(6,"Result",Request="B")],6)["status"]=="REQUEST_RESULT_MISMATCH"
    assert assess(p+[r(6,"Result",Request="A",Error="BROKER_MARGIN_OVER_50_PERCENT")],6)["local_guard_results"]==1
    assert assess(p+[r(6,"Event")],6)["status"]=="UNRECONCILED_BEFORE_NEXT_EVENT"
    assert assess(p+[r(7,"Event")],7)["status"]=="INPUT_INCOMPLETE"
    assert assess([r(1,"Event")],1)["status"]=="REPLAY_BASELINE_MISSING"
    assert assess(p,4)["eligibility"]=="UNKNOWN_NO_NATIVE_REPLAY"
    print("8 synthetic checks passed")

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--journal")
    parser.add_argument("--watermark",type=int)
    args=parser.parse_args()
    if args.self_test:
        test()
    else:
        if args.journal is None or args.watermark is None:
            parser.error("--journal and --watermark required")
        with open(args.journal,encoding="utf-8") as f:
            print(json.dumps(assess([json.loads(l) for l in f if l.strip()],args.watermark)))
