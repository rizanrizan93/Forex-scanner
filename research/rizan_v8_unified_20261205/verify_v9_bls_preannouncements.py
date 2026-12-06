"""Find contemporaneous BLS release schedules for the CP70 event windows."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from audit_v9_news_archive_scope import schedule
from fetch_v9_alfred_form import download
from prepare_v9_xau_point_in_time import NEW_YORK, utc
from run_replay import digest


ARCHIVE = "https://www.bls.gov/news.release/archives/"
SLUG = {"CPI":"cpi","NFP":"empsit","JOLTS":"jolts","ECI":"eci","PPI":"ppi"}
PATTERN = re.compile(
    r"(?:scheduled\s+(?:to be released|to be published|for release)|rescheduled and will be published)"
    r"\s+on\s+(?:[A-Za-z]+,\s*)?"
    r"(?P<date>[A-Za-z]+\s+\d{1,2},\s*\d{4})\s*,?\s+at\s+"
    r"(?P<clock>\d{1,2}:\d\d)\s*(?P<meridiem>[ap])\s*\.?\s*m\.?", re.IGNORECASE)


class AnnouncementText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self,data):
        self.parts.append(data)


def source_check(cache, kind, previous, event):
    previous_local = previous.astimezone(NEW_YORK)
    filename = f"{SLUG[kind]}_{previous_local:%m%d%Y}.htm"
    path = cache / filename
    url = ARCHIVE + filename
    try:
        download(url,path)
    except subprocess.CalledProcessError as exc:
        return {"url":url,"status":"FETCH_FAILED","exit":exc.returncode}

    parser = AnnouncementText()
    parser.feed(path.read_text(errors="replace"))
    text = " ".join(unicodedata.normalize("NFKC"," ".join(parser.parts)).replace("\ufffd"," ").split())
    announced = set()
    for match in PATTERN.finditer(text):
        day = datetime.strptime(match["date"],"%B %d, %Y").date()
        clock = datetime.strptime(match["clock"]+match["meridiem"].upper()+"M","%I:%M%p").time()
        announced.add(datetime.combine(day,clock,tzinfo=NEW_YORK).astimezone(timezone.utc))
    available = datetime.combine(previous_local.date()+timedelta(days=1),time(),tzinfo=NEW_YORK).astimezone(timezone.utc)
    if len(announced)==1:
        status = "DATED_PREANNOUNCEMENT_MATCH" if event in announced else "DATED_PREANNOUNCEMENT_DIFFERS"
    else:
        status = "AMBIGUOUS_OR_MISSING_NEXT_RELEASE"
    return {"url":url,"sha256":digest(path),"status":status,"predecessor_release_utc":previous.isoformat(),
            "conservative_available_utc":available.isoformat(),"scheduled_utc":[x.isoformat() for x in sorted(announced)]}


def main():
    parser = argparse.ArgumentParser()
    for name in ("schedule-cache","release-cache","scope","output"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    args = parser.parse_args()
    args.release_cache.mkdir(parents=True,exist_ok=True)
    timelines = defaultdict(list)
    for year in range(2011,2027):
        for at,kind,_ in schedule(year,args.schedule_cache)[0]:
            timelines[kind].append(at)
    predecessors = {(kind,later):earlier for kind,events in timelines.items()
                    for earlier,later in zip(sorted(set(events)),sorted(set(events))[1:])}
    scope = json.loads(args.scope.read_text())
    def check(window):
        kind, event = window["type"],utc(window["reported_event_utc"])
        prev = predecessors.get((kind,event))
        evidence = source_check(args.release_cache,kind,prev,event) if prev else {"status":"NO_PREDECESSOR"}
        return dict(window,publication_evidence=evidence)
    with ThreadPoolExecutor(max_workers=4) as workers:
        rows = list(workers.map(check,scope["windows_requiring_publication_proof"]))
    counts = Counter(row["publication_evidence"]["status"] for row in rows)
    result = {"status":"PARTIAL_DATED_ANNOUNCEMENT_SOURCE_AUDIT",
              "scope_manifest_sha256":digest(args.scope),"counts":dict(counts),"events":rows,
              "qualification":"Positive source proof only. Original dates that were subsequently revised can be absent from the final calendar index. Complete schedule revision and cancellation coverage, and FOMC clock times, remain separately required."}
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print(dict(counts))


if __name__ == "__main__":
    main()
