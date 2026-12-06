"""Scope contemporaneous calendar recovery with BLS final schedules as a lookup only."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import unicodedata

from fetch_v9_alfred_form import download
from prepare_v9_xau_point_in_time import LOOK_AHEAD, LOOK_BACK, NEW_YORK, utc
from run_replay import FROZEN_XAU_TAPE, digest


URL = "https://www.bls.gov/schedule/{year}/home.htm"
TITLES = {
    "CPI":"Consumer Price Index for ",
    "NFP":"Employment Situation for ",
    "JOLTS":"Job Openings and Labor Turnover",
    "ECI":"Employment Cost Index for ",
    "PPI":"Producer Price Index for ",
}


class ScheduleRows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cells = None
        self.current = None
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.cells = []
        elif tag == "td" and self.cells is not None:
            self.current = []

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "td" and self.current is not None:
            text = unicodedata.normalize("NFKC","".join(self.current))
            self.cells.append(" ".join(text.split()))
            self.current = None
        elif tag == "tr" and self.cells is not None:
            self.rows.append(self.cells)
            self.cells = None
            self.current = None


def schedule(year, cache):
    url = URL.format(year=year)
    page = cache / f"bls-schedule-{year}.html"
    download(url,page)
    parser = ScheduleRows()
    parser.feed(page.read_text())
    rows = []
    for cells in parser.rows:
        if len(cells) != 3:
            continue
        day, clock, title = cells
        kind = next((key for key,prefix in TITLES.items() if title.startswith(prefix)),None)
        if kind is None:
            continue
        at = datetime.strptime(f"{day} {clock}","%A, %B %d, %Y %I:%M %p")
        if at.year != year:
            raise ValueError(f"Unexpected schedule year in {url}: {at}")
        rows.append((at.replace(tzinfo=NEW_YORK).astimezone(timezone.utc),kind,title))
    if set(TITLES) != {row[1] for row in rows}:
        raise ValueError(f"Incomplete scheduled-event families in {url}")
    return rows, {"url":url,"source_sha256":digest(page),"rows":len(rows)}


def main():
    cli = argparse.ArgumentParser()
    for name in ("cache","output","tape","context"):
        cli.add_argument(f"--{name}",type=Path,required=True)
    args = cli.parse_args()
    if digest(args.tape) != FROZEN_XAU_TAPE:
        raise ValueError("Unexpected CP59 raw XAU tape")
    context_manifest = json.loads(args.context.with_suffix(".manifest.json").read_text())
    if context_manifest["output_sha256"] != digest(args.context):
        raise ValueError("Unexpected CP68 context")
    args.cache.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as workers:
        data = list(workers.map(lambda year:schedule(year,args.cache),range(2012,2027)))
    signals = {utc(r["At"]):r["Side"] for r in json.loads(args.tape.read_text())["Signals"]}
    with args.context.open(newline="") as f:
        eligible = set()
        for row in csv.DictReader(f):
            at = utc(row["decision_utc"])
            field = "yield_buy_allowed" if signals[at]==1 else "yield_sell_allowed"
            if row[field]=="True":
                eligible.add(at)
    all_events = [row for rows,_ in data for row in rows]
    hits = defaultdict(set)
    events_hit = Counter()
    windows = []
    for event, kind, title in all_events:
        overlap = sorted(at for at in eligible if at-LOOK_BACK <= event <= at+LOOK_AHEAD)
        if overlap:
            events_hit[kind] += 1
            hits[kind].update(overlap)
            windows.append({"type":kind,"release_title":title,"reported_event_utc":event.isoformat(),
                            "candidate_count":len(overlap)})
    affected = set().union(*hits.values())
    result = {"status":"HISTORICAL_SEARCH_INDEX_ONLY",
              "scope":"Final archive schedule dates are leads for locating earlier announcements. No archive-derived decision mask or native replay.",
              "raw_tape_sha256":FROZEN_XAU_TAPE,"vintage_context_sha256":context_manifest["output_sha256"],
              "original_opportunities":len(signals),"yield_eligible":len(eligible),
              "final_archived_events":len(all_events),"events_with_eligible_windows":dict(events_hit),
              "possible_impacted_opportunities":len(affected),
              "possible_impacted_2019_onward":sum(at.year>=2019 for at in affected),
              "archive_pages":[meta for _,meta in data],"windows_requiring_publication_proof":windows}
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print({key:value for key,value in result.items() if key not in ("archive_pages","windows_requiring_publication_proof")})


if __name__ == "__main__":
    main()
