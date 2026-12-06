"""Historical forward-fold diagnostic from verified continuous-wallet summaries."""
from argparse import ArgumentParser
import json
import math
from pathlib import Path

ARMS = ("rank-with-headroom","rank-defensive-edge","rank-xau-downside-guard","rank-xau-intermarket")


def load(directory):
    data = {}
    for arm in ARMS:
        data[arm] = {}
        for cost in (1,2):
            raw = json.loads((directory / f"{arm}_B{cost}.json").read_text())
            if raw["arm"] != arm or raw["cost"] != cost:
                raise ValueError(f"Wrong native receipt for {arm} at cost {cost}")
            data[arm][cost] = {
                "sha256": raw["raw_receipt_sha256"],
                "annual": {a["Year"]:a for a in raw["annual"]}
            }
    return data


def score(arm, first, end):
    value = {}
    for cost in (1,2):
        rows = arm[cost]["annual"]
        ratio = rows[end]["End"]/rows[first]["Start"]
        if not math.isfinite(ratio) or ratio <= 0:
            raise ValueError("Expected positive finite native wealth")
        if max(rows[y]["AnnualEquityDDPct"] for y in range(first,end+1)) >= 60:
            return None
        value[cost] = math.log(ratio)
    return value


def results(data):
    folds=[]
    for year in range(2015,2026):
        training = {arm:score(d,year-3,year-1) for arm,d in data.items()}
        eligible = sorted([a for a,v in training.items() if v is not None],
            key=lambda a: (-min(training[a].values()),a))
        if not eligible:
            folds.append({"test_year":year,"selected":None,"reason":"NO_ELIGIBLE_TRAINING_ARM"})
            continue
        selected = eligible[0]
        window = {
            a:{str(c):{
                "return_fraction": d[c]["annual"][year]["End"]/d[c]["annual"][year]["Start"]-1,
                "basket_count": d[c]["annual"][year]["Baskets"],
                "annual_equity_dd_pct": d[c]["annual"][year]["AnnualEquityDDPct"]}
               for c in (1,2)} for a,d in data.items()
        }
        folds.append({
            "test_year":year,"train_start":year-3,"train_end":year-1,"selected":selected,
            "training_log_growth":training,"unchained_validation":window,
            "selected_validation_worst_return": min(v["return_fraction"] for v in window[selected].values())
        })
    return folds


if __name__ == "__main__":
    p=ArgumentParser()
    p.add_argument("--receipts", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args=p.parse_args()
    native=load(args.receipts)
    result={
        "status":"HISTORICAL_ROLLING_DIAGNOSTIC_NO_PROSPECTIVE_PROMOTION",
        "scope":"Candidate selection uses completed earlier reporting windows. Continuations inherit each independent native wallet. No stitched portfolio or total balance across folds.",
        "source_raw_receipt_sha256": {arm:{c:x["sha256"] for c,x in axes.items()} for arm,axes in native.items()},
        "prereg":"CP54_ROLLING_SELECTION_PREREG.json",
        "folds":results(native)
    }
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
